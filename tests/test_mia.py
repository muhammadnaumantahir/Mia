from ultron.server.mia_sps import command, overview


def test_mia(tmp_path):
    assert len(overview()["layers"]) == 10
    assert len(overview()["capabilities"]) == 9
    assert command("hello", tmp_path) is None
    assert command("/tasks", tmp_path) == "No open tasks."
    assert command("/task Buy milk", tmp_path) == "Task saved."
    assert command("/tasks", tmp_path) == "Buy milk"
    assert "Buy milk" not in str(overview())


def test_mia_rejects_multiline_title(tmp_path):
    assert command("/task bad\ntitle", tmp_path).startswith("Use /task")
    assert command("/tasks", tmp_path) == "No open tasks."
