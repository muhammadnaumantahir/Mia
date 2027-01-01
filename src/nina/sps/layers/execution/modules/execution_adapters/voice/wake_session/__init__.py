"""Session-only hands-free activation using a separate offline recognizer."""

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from nina.sps.layers.cognitive.modules.intent_interpretation.voice.wake_phrase import (
    stop_request,
    wake_request,
)
from nina.sps.layers.governance.modules.authorization.voice import can_listen


class WakeSession(QObject):
    changed = Signal()

    def __init__(self, assistant, settings, recognizer, parent=None):
        super().__init__(parent)
        self.assistant, self.settings, self.rec = assistant, settings, recognizer
        self.awaiting = False
        self.after_reply = False
        self.prefix = False
        self.enabled = False
        self.owns_question = False
        if hasattr(assistant, "replyTextChanged"):
            assistant.replyTextChanged.connect(self.reply_ready)
        self.error = ""
        self.split_timeout = QTimer(self, singleShot=True)
        self.split_timeout.timeout.connect(self.expire_prefix)
        self.followup = QTimer(self, singleShot=True)
        self.followup.timeout.connect(assistant.stopAndSend)
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.capture)
        self.end = QTimer(self, singleShot=True)
        if recognizer is not None:
            self.end.timeout.connect(recognizer.stop)
            recognizer.final.connect(self.transcribed)
            recognizer.failed.connect(self.failed)
            assistant.stateChanged.connect(self.sync)
            assistant.mutedChanged.connect(self.sync)
            settings.changed.connect(self.setting_changed)

    @Property(bool, notify=changed)
    def active(self):
        return self.enabled

    @Property(str, notify=changed)
    def message(self):
        return self.error

    def expire_prefix(self):
        self.prefix = False

    def reply_ready(self):
        if self.enabled and self.after_reply:
            self.awaiting = self.settings.values.get("voice.followup", False)
            self.after_reply = False
            self.changed.emit()

    @Property(bool, notify=changed)
    def awaitingReply(self):
        return self.awaiting and self.assistant.state == "idle"

    def setting_changed(self, key):
        if key.startswith(("ai.", "voice.")):
            self.setActive(False)

    @Slot(bool)
    def setActive(self, value):
        self.prefix = self.after_reply = self.awaiting = False
        self.split_timeout.stop()
        if not value and self.owns_question:
            self.owns_question = False
            self.followup.stop()
            self.enabled = False
            self.assistant.cancel()
        self.error = ""
        self.enabled = bool(value and self.rec and can_listen(self.assistant, self.settings.values))
        self.sync()
        self.changed.emit()

    def sync(self):
        if self.assistant.state != "listening":
            self.owns_question = False
            self.followup.stop()
        if self.assistant.state in ("error", "listening", "thinking"):
            self.awaiting = False
            self.prefix = False
        if self.assistant.state in ("idle", "error"):
            self.after_reply = False
        self.changed.emit()
        if (
            self.enabled
            and self.assistant.state in ("thinking", "speaking")
            and self.end.isActive()
            and getattr(self.rec, "capture_mode", "") == "interrupt"
            and can_listen(self.assistant, self.settings.values)
            and getattr(self.rec, "busy", False)
        ):
            # Preserve an interruption already in progress when the first reply arrives.
            return
        self.timer.stop()
        self.end.stop()
        if self.rec is None:
            return
        self.rec.cancel()
        if self.enabled and not can_listen(self.assistant, self.settings.values):
            self.enabled = self.awaiting = self.prefix = self.after_reply = False
            self.changed.emit()
        if self.enabled and self.assistant.state in ("idle", "speaking", "thinking"):
            self.timer.start(150)

    def capture(self):
        if self.enabled and self.assistant.state in ("idle", "speaking", "thinking"):
            self.rec.set_device_id(self.settings.values["voice.inputDevice"])
            busy = self.assistant.state in ("thinking", "speaking")
            mode = "interrupt" if busy else "followup" if self.awaiting else "wake"
            if hasattr(self.rec, "set_capture_mode"):
                self.rec.set_language(self.settings.values.get("voice.language", "auto"))
                self.rec.set_capture_mode(mode)
                # The endpoint detector normally completes the turn before this safety cap.
                self.end.start(2600 if busy else 6000 if self.awaiting else 30000)
            else:
                self.end.start(2200 if busy else 6000 if self.awaiting else 4000)
            self.rec.start()

    def transcribed(self, text):
        if self.enabled and self.assistant.state in ("speaking", "thinking"):
            request = wake_request(text)
            if request is None or (request and not stop_request(request)):
                self.sync()
                return
            self.awaiting = self.after_reply = False
            if self.assistant.state == "speaking":
                self.assistant.stopSpeaking()
            else:
                self.assistant.cancel()
            # Never forward captured speaker audio. Only re-arm after a bare wake.
            if not request:
                self.listen_for_question()
            else:
                self.sync()
            return
        if not self.enabled or self.assistant.state != "idle":
            return
        text = text.strip()
        request = wake_request(("Hey " if self.prefix else "") + text)
        if request is None:
            request = wake_request(text)
        self.prefix = text.casefold().strip(" .,!?،۔") in {"hey", "ہیے", "ہے", "हे"}
        if self.prefix:
            self.split_timeout.start(4500)
            self.sync()
            return
        self.split_timeout.stop()
        activated = request is not None
        if self.awaiting:
            self.awaiting = False
            if stop_request(text) or text.lower().strip(" .!?") in {"cancel", "done", "ختم"}:
                self.setActive(False)
                return
            if request is None:
                request = text
        self.changed.emit()
        if request is None:
            self.sync()
        elif stop_request(request):
            self.awaiting = False
            self.sync()
        elif request:
            self.after_reply = activated
            submit = getattr(self.assistant, "submitVoice", self.assistant.submitText)
            submit(request)
        else:
            self.listen_for_question()

    def listen_for_question(self):
        self.after_reply = True
        self.assistant.toggleMicrophone()
        if self.assistant.state == "listening":
            self.owns_question = True
            self.followup.start(8000)

    def failed(self, message):
        self.awaiting = self.prefix = False
        if message.startswith("No speech was detected"):
            self.sync()
        else:
            self.setActive(False)
            self.error = message
            self.changed.emit()
