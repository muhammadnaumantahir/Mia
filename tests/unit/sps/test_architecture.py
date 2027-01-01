from nina.sps.architecture import SPS_LAYERS, get_layer


def test_sps_has_exactly_ten_canonical_layers() -> None:
    assert len(SPS_LAYERS) == 10
    assert [layer.layer_id for layer in SPS_LAYERS] == [
        "L1", "L2", "L3", "L4", "L5",
        "L6", "L7", "L8", "L9", "L10",
    ]


def test_sps_layer_names_are_canonical_and_unique() -> None:
    names = [layer.name for layer in SPS_LAYERS]
    assert names == [
        "Software DNA",
        "Governance",
        "Cognitive",
        "Knowledge",
        "Experience",
        "Meta-Learning",
        "Adaptation",
        "Evolution",
        "Verification",
        "Execution",
    ]
    assert len(names) == len(set(names))


def test_brain_is_not_an_sps_layer() -> None:
    assert all(layer.name != "Brain" for layer in SPS_LAYERS)


def test_layer_lookup_is_case_insensitive() -> None:
    assert get_layer("l3").name == "Cognitive"


def test_unknown_layer_raises_key_error() -> None:
    try:
        get_layer("L11")
    except KeyError:
        return
    raise AssertionError("Unknown layer IDs must raise KeyError.")
