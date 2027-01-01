from unittest.mock import patch
from mia.app import Turn, reply, HTTPException

def test_chat():
    turn=Turn(model="local",messages=[dict(role="user",content="Hi")])
    with patch("mia.app.chat",return_value="Hello") as service:
        assert reply(turn)=={"content":"Hello"}
        assert service.call_args.args[1][-1]["content"]=="Hi"
    with patch("mia.app.chat",side_effect=OSError):
        try:
            reply(turn)
        except HTTPException as e:
            assert e.status_code==503
        else:
            raise AssertionError()
