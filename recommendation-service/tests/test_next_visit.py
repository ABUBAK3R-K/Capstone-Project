from scripts.next_visit_demo import evaluate, transitions


def event(time,place,user="one",action="visit"):
    return dict(user_id=user,created_at=time,place_id=place,interaction_type=action)


def test_only_ordered_distinct_visits_for_each_person():
    rows=[event(6,"b"),event(1,"a"),event(2,"c","other"),event(3,"d",action="view"),
          event(4,"a"),event(5,"e",action="favorite")]
    assert list(transitions(rows)) == [(6,"one","a","b")]


def test_holdout_has_no_effect_on_predictions():
    ids="abcdef"
    data={"places":[dict(id=x,category="Food") for x in ids],
          "ranking":[[[j,j] for j in range(6) if j!=i] for i in range(6)]}
    rows=[event(i,x) for i,x in enumerate("abababababa")]
    first=evaluate(data,rows)
    second=evaluate(data,rows[:-1]+[event(10,"e")])
    assert first["training"]==8 and first["testing"]==2
    assert first["predictions"]==second["predictions"]
    assert first["metrics"]["Transitions"]["recall3"]==1
    assert second["metrics"]["Transitions"]["recall3"]==.5
