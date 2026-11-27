from grammarless.keywords import pick_keywords


def test_same_seed_same_pick():
    kws = [f"k{i}" for i in range(20)]
    assert pick_keywords(kws, 7) == pick_keywords(kws, 7)
    assert len(pick_keywords(kws, 7)) == 5 and set(pick_keywords(kws, 7)) <= set(kws)


def test_different_seeds_can_differ():
    kws = [f"k{i}" for i in range(20)]
    assert len({tuple(pick_keywords(kws, s)) for s in range(10)}) > 1


def test_fewer_than_n_returns_all_in_order():
    assert pick_keywords(["a", "b"], 1) == ["a", "b"]


def test_duplicates_ignored():
    assert sorted(pick_keywords(["a", "a", "b"], 1)) == ["a", "b"]


def test_custom_n():
    assert len(pick_keywords([f"k{i}" for i in range(10)], 1, n=3)) == 3
