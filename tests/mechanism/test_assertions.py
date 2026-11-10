import math
from collections.abc import Callable

import pytest
from build123d import (
    Axis,
    Box,
    BuildPart,
    Cylinder,
    Face,
    Location,
    Locations,
    Part,
    Plane,
    Pos,
    Rot,
    Shell,
    Solid,
    Sphere,
    Torus,
    Vector,
    Wire,
)

from cad_khana.mechanism import assertions
from cad_khana.mechanism.assembly import Assembly, RevoluteJoint
from cad_khana.mechanism.assertions import JointWindow, evaluate


def _cube(size: float = 10):
    with BuildPart() as p:
        Box(size, size, size)
    return p.part


def test_empty_assembly_produces_no_results():
    assert evaluate(Assembly()) == ()


def test_no_interference_passes_for_separated_parts():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_no_interference("a", "b")
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.detail is None


def test_no_interference_passes_for_face_touching_parts():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((10, 0, 0)))
        .assert_no_interference("a", "b")
    )
    assert evaluate(a)[0].passed


def test_no_interference_fails_for_overlapping_parts():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((5, 0, 0)))
        .assert_no_interference("a", "b")
    )
    result = evaluate(a)[0]
    assert not result.passed
    assert "interference" in result.detail.lower()


def test_no_interference_default_name_contains_both_parts():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_no_interference("a", "b")
    )
    name = evaluate(a)[0].name
    assert "a" in name and "b" in name


def test_no_interference_custom_name_is_respected():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_no_interference("a", "b", name="custom_rule")
    )
    assert evaluate(a)[0].name == "custom_rule"


def test_distance_min_fails_when_parts_touch():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((10, 0, 0)))
        .assert_distance("a", "b", min_mm=0.2)
    )
    assert not evaluate(a)[0].passed


def test_distance_min_fails_when_parts_interfere():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((5, 0, 0)))
        .assert_distance("a", "b", min_mm=0.2)
    )
    assert not evaluate(a)[0].passed


def test_interference_passes_for_overlapping_parts():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((5, 0, 0)))
        .assert_interference("a", "b")
    )
    result = evaluate(a)[0]
    assert result.passed
    assert result.detail is None


def test_interference_fails_for_separated_parts():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_interference("a", "b")
    )
    result = evaluate(a)[0]
    assert not result.passed
    assert "expected interference absent" in result.detail.lower()


def test_interference_fails_for_face_touching_parts():
    # Face-touching has zero intersection volume, so the regression
    # alarm should fire — the overlap this assertion was guarding is
    # no longer there.
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((10, 0, 0)))
        .assert_interference("a", "b")
    )
    assert not evaluate(a)[0].passed


def test_interference_reason_appears_in_failure_detail():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_interference("a", "b", reason="junction design pending")
    )
    result = evaluate(a)[0]
    assert not result.passed
    assert "junction design pending" in result.detail


def test_interference_reason_recorded_on_pass():
    # A reason labels the claim, and a label is as true on a pass — the
    # assert_scalar rule, not assert_solid_count's failure hypothesis.
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((9, 0, 0)))
        .assert_interference("a", "b", reason="junction design pending")
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.detail == "reason: junction design pending"


def test_known_overlap_reason_recorded_on_pass():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((9, 0, 0)))
        .assert_no_interference_between(
            ("a",), ("b",), known_overlaps=[("a", "b", "junction pending")]
        )
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.detail == "reason: junction pending"


def test_interference_default_name_contains_both_parts():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((5, 0, 0)))
        .assert_interference("a", "b")
    )
    name = evaluate(a)[0].name
    assert "a" in name and "b" in name


def test_interference_custom_name_is_respected():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((5, 0, 0)))
        .assert_interference("a", "b", name="custom_rule")
    )
    assert evaluate(a)[0].name == "custom_rule"


def test_multiple_assertions_all_evaluated_in_order():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_no_interference("a", "b", name="first")
        .assert_distance("a", "b", min_mm=5, name="second")
    )
    results = evaluate(a)
    assert [r.name for r in results] == ["first", "second"]
    assert all(r.passed for r in results)


def test_failures_and_passes_coexist():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((5, 0, 0)))
        .assert_no_interference("a", "b")
        .assert_distance("a", "b", min_mm=0.2)
    )
    results = evaluate(a)
    assert len(results) == 2
    assert all(not r.passed for r in results)


def test_assertion_against_absent_part_is_skipped():
    # A detail-only assertion (e.g. against a fastener applied by an
    # override) must not crash a standalone run that lacks the part.
    a = Assembly().with_part("a", _cube()).assert_no_interference("a", "bolt")
    (result,) = evaluate(a)
    assert result.passed is None
    assert "skipped" in result.detail
    assert "bolt" in result.detail
    assert result.skipped == "absent_part"


def test_evaluated_assertions_carry_no_skip_class():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((5, 0, 0)))
        .with_part("c", _cube(), location=Location((50, 0, 0)))
        .assert_no_interference("a", "b")
        .assert_no_interference("a", "c")
    )
    failed, passed = evaluate(a)
    assert (failed.passed, passed.passed) == (False, True)
    assert failed.skipped is None and passed.skipped is None


def test_expected_interference_against_absent_part_is_skipped():
    a = Assembly().with_part("a", _cube()).assert_interference("a", "bolt")
    (result,) = evaluate(a)
    assert result.passed is None


def test_skip_detail_names_every_missing_part():
    a = Assembly().with_part("a", _cube()).assert_distance("bolt", "nut", min_mm=1)
    (result,) = evaluate(a)
    assert "bolt" in result.detail and "nut" in result.detail


def test_skipped_and_failed_assertions_coexist():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((5, 0, 0)))
        .assert_no_interference("a", "b", name="real_failure")
        .assert_distance("a", "bolt", min_mm=0.2, name="detail_only")
    )
    by_name = {r.name: r for r in evaluate(a)}
    assert by_name["real_failure"].passed is False
    assert by_name["detail_only"].passed is None


def test_anchors_coincident_passes_when_beliefs_agree():
    # Two units each export their belief of a shared datum in their
    # own frame; the parent composes and asserts coincidence.
    deck = Assembly().with_anchor("top", Location((0, 0, 890)))
    chain = Assembly().with_anchor("deck_top", Location((0, 0, -140)))
    top = (
        Assembly()
        .with_subassembly("m05", deck)
        .with_subassembly("chain", chain, location=Location((0, 0, 1030)))
        .assert_anchors_coincident("m05.top", "chain.deck_top")
    )
    (result,) = evaluate(top)
    assert result.passed
    assert result.name == "anchors_coincident:m05.top/chain.deck_top"


def test_anchors_coincident_fails_on_drift_with_distance_detail():
    deck = Assembly().with_anchor("top", Location((0, 0, 890)))
    chain = Assembly().with_anchor("deck_top", Location((0, 0, -150)))
    top = (
        Assembly()
        .with_subassembly("m05", deck)
        .with_subassembly("chain", chain, location=Location((0, 0, 1030)))
        .assert_anchors_coincident("m05.top", "chain.deck_top")
    )
    (result,) = evaluate(top)
    assert not result.passed
    assert "10.000000mm" in result.detail


def test_anchors_coincident_tolerance_is_respected():
    a = (
        Assembly()
        .with_anchor("x", Location((0, 0, 0)))
        .with_anchor("y", Location((0.05, 0, 0)))
        .assert_anchors_coincident("x", "y", tol_mm=0.1)
    )
    (result,) = evaluate(a)
    assert result.passed


def test_anchors_coincident_honors_joint_angle_applied_after_declaration():
    # The assertion re-resolves at evaluate time: declaring at angle 0
    # then rotating the jointed subtree moves its anchor off target.
    from build123d import Axis

    from cad_khana.mechanism.assembly import RevoluteJoint

    unit = Assembly().with_anchor("tip", Location((10, 0, 0)))
    top = (
        Assembly()
        .with_anchor("target", Location((10, 0, 0)))
        .with_subassembly("arm", unit, joint=RevoluteJoint(axis=Axis.Z, frame="local"))
        .assert_anchors_coincident("target", "arm.tip")
    )
    (at_rest,) = evaluate(top)
    assert at_rest.passed
    (rotated,) = evaluate(top.with_joint_angle("arm", 90.0))
    assert not rotated.passed


# --- assert_tangent_contact ---------------------------------------------


def test_tangent_contact_passes_for_face_touching_parts():
    a = (
        Assembly()
        .with_part("foot", _cube())
        .with_part("rail", _cube(), location=Location((10, 0, 0)))
        .assert_tangent_contact("foot", "rail")
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.detail is None
    assert abs(result.value) < 1e-6


def test_tangent_contact_fails_on_gap_with_gap_in_detail():
    # The case assert_no_interference can't see: a rest that floated
    # 3 mm off its support still passes the no-overlap check.
    a = (
        Assembly()
        .with_part("foot", _cube())
        .with_part("rail", _cube(), location=Location((13, 0, 0)))
        .assert_tangent_contact("foot", "rail")
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert "gap" in result.detail
    assert abs(result.value - 3.0) < 1e-6


def test_tangent_contact_fails_on_overlap():
    a = (
        Assembly()
        .with_part("foot", _cube())
        .with_part("rail", _cube(), location=Location((5, 0, 0)))
        .assert_tangent_contact("foot", "rail")
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert "overlap" in result.detail


def test_tangent_contact_tol_absorbs_placement_noise():
    a = (
        Assembly()
        .with_part("foot", _cube())
        .with_part("rail", _cube(), location=Location((10.0005, 0, 0)))
        .assert_tangent_contact("foot", "rail")
    )
    assert evaluate(a)[0].passed


def test_tangent_contact_gap_above_tol_fails():
    a = (
        Assembly()
        .with_part("foot", _cube())
        .with_part("rail", _cube(), location=Location((10.1, 0, 0)))
        .assert_tangent_contact("foot", "rail")
    )
    assert evaluate(a)[0].passed is False


def test_tangent_contact_custom_tol_is_respected():
    a = (
        Assembly()
        .with_part("foot", _cube())
        .with_part("rail", _cube(), location=Location((10.1, 0, 0)))
        .assert_tangent_contact("foot", "rail", tol_mm=0.2)
    )
    assert evaluate(a)[0].passed


def test_tangent_contact_against_absent_part_is_skipped():
    a = Assembly().with_part("a", _cube()).assert_tangent_contact("a", "bolt")
    (result,) = evaluate(a)
    assert result.passed is None
    assert "bolt" in result.detail


def test_tangent_contact_auto_name():
    a = (
        Assembly()
        .with_part("foot", _cube())
        .with_part("rail", _cube(), location=Location((10, 0, 0)))
        .assert_tangent_contact("foot", "rail")
    )
    assert evaluate(a)[0].name == "tangent_contact:foot/rail"


# --- assert_allowed_contact ---------------------------------------------


def test_allowed_contact_passes_within_max_and_records_volume():
    # 1 mm penetration of 10x10 faces: 100 mm^3 of intended overlap.
    a = (
        Assembly()
        .with_part("shaft", _cube())
        .with_part("bore", _cube(), location=Location((9, 0, 0)))
        .assert_allowed_contact("shaft", "bore", max_overlap_mm3=150)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.detail is None
    assert abs(result.value - 100.0) < 1e-3


def test_allowed_contact_fails_above_max():
    a = (
        Assembly()
        .with_part("shaft", _cube())
        .with_part("bore", _cube(), location=Location((9, 0, 0)))
        .assert_allowed_contact("shaft", "bore", max_overlap_mm3=50)
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert "above max" in result.detail


def test_allowed_contact_gap_passes_without_min():
    # Contact is allowed, not required.
    a = (
        Assembly()
        .with_part("shaft", _cube())
        .with_part("bore", _cube(), location=Location((20, 0, 0)))
        .assert_allowed_contact("shaft", "bore", max_overlap_mm3=150)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.value == 0.0


def test_allowed_contact_min_makes_engagement_the_claim():
    # A press-fit drifting back to a clearance fit must fail loudly —
    # the original workaround modeled the bore oversize to appease
    # assert_no_interference, and nothing caught the lie.
    a = (
        Assembly()
        .with_part("shaft", _cube())
        .with_part("bore", _cube(), location=Location((20, 0, 0)))
        .assert_allowed_contact(
            "shaft", "bore", max_overlap_mm3=150, min_overlap_mm3=50
        )
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert "below min" in result.detail


def test_allowed_contact_reason_appears_in_failure_detail():
    a = (
        Assembly()
        .with_part("shaft", _cube())
        .with_part("bore", _cube(), location=Location((9, 0, 0)))
        .assert_allowed_contact("shaft", "bore", max_overlap_mm3=50, reason="press fit")
    )
    (result,) = evaluate(a)
    assert "press fit" in result.detail


def test_allowed_contact_reason_recorded_on_pass():
    # The 09-18 misreading: a green file showed the overlap and nowhere
    # said why it was allowed.
    a = (
        Assembly()
        .with_part("shaft", _cube())
        .with_part("bore", _cube(), location=Location((9, 0, 0)))
        .assert_allowed_contact(
            "shaft", "bore", max_overlap_mm3=150, reason="press fit"
        )
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.detail == "reason: press fit"


def test_allowed_contact_without_reason_passes_with_no_detail():
    a = (
        Assembly()
        .with_part("shaft", _cube())
        .with_part("bore", _cube(), location=Location((9, 0, 0)))
        .assert_allowed_contact("shaft", "bore", max_overlap_mm3=150)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.detail is None


def test_allowed_contact_bound_tolerates_solver_noise():
    a = (
        Assembly()
        .with_part("shaft", _cube())
        .with_part("bore", _cube(), location=Location((9, 0, 0)))
        .assert_allowed_contact("shaft", "bore", max_overlap_mm3=100 - 1e-9)
    )
    assert evaluate(a)[0].passed


def test_allowed_contact_against_absent_part_is_skipped():
    a = (
        Assembly()
        .with_part("a", _cube())
        .assert_allowed_contact("a", "bolt", max_overlap_mm3=1)
    )
    (result,) = evaluate(a)
    assert result.passed is None


def test_allowed_contact_auto_name_carries_bounds():
    a = (
        Assembly()
        .with_part("shaft", _cube())
        .with_part("bore", _cube(), location=Location((9, 0, 0)))
        .assert_allowed_contact(
            "shaft", "bore", max_overlap_mm3=150, min_overlap_mm3=50
        )
    )
    assert evaluate(a)[0].name == "allowed_contact:shaft/bore>=50<=150"


# --- assert_distance ----------------------------------------------------


def test_distance_min_bound_passes_and_records_value():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_distance("a", "b", min_mm=5)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.detail is None
    assert abs(result.value - 10.0) < 1e-6


def _close(got: float, want: float) -> bool:
    return abs(got - want) < 1e-6


def _boxes(b_at: tuple[float, float, float]) -> Assembly:
    return (
        Assembly()
        .with_part("a", Box(10, 10, 10))
        .with_part("b", Box(10, 10, 10), location=Location(b_at))
    )


def test_distance_records_its_witness_points_on_each_part():
    """The nearest pair, one point on each part, so a feature that
    becomes the nearest pair shows even while the claim stays green."""
    (result,) = evaluate(_boxes((20, 0, 3)).assert_distance("a", "b", min_mm=5))
    assert result.witness_mm is not None
    (ax, _, az), (bx, _, bz) = result.witness_mm
    assert _close(ax, 5.0) and _close(bx, 15.0)
    assert -2 - 1e-6 <= az <= 5 + 1e-6 and _close(az, bz)


def test_distance_records_its_witness_on_a_failure_too():
    (result,) = evaluate(_boxes((20, 0, 0)).assert_distance("a", "b", max_mm=5))
    assert result.passed is False
    assert result.witness_mm is not None
    (ax, _, _), (bx, _, _) = result.witness_mm
    assert _close(ax, 5.0) and _close(bx, 15.0)


def test_a_directed_or_datum_plane_distance_records_no_witness():
    """An extent along a direction or to a plane is read off a projection,
    not a pair of points."""
    a = (
        _boxes((0, 0, 20))
        .assert_distance("a", "b", along="Z", min_mm=5)
        .assert_distance("a", Plane.XY.offset(-20), min_mm=5)
    )
    assert [r.witness_mm for r in evaluate(a)] == [None, None]


# --- distance: one part inside another ----------------------------------
#
# The kernel's distance between two parts is shell to shell, so it is
# positive when one solid lies wholly inside the other.


def _cube_in_rod() -> Assembly:
    """A 4 mm cube centred in a Ø8 x 60 rod: shells 1.17 mm apart."""
    return (
        Assembly().with_part("cube", Box(4, 4, 4)).with_part("rod", Cylinder(4.0, 60.0))
    )


def test_distance_reads_zero_for_a_part_inside_another():
    (result,) = evaluate(_cube_in_rod().assert_distance("cube", "rod", min_mm=0.5))
    assert result.passed is False
    assert result.value == 0.0
    assert result.detail is not None and "cube lies inside rod" in result.detail


def test_distance_names_the_inner_part_whichever_side_it_is_declared_on():
    (result,) = evaluate(_cube_in_rod().assert_distance("rod", "cube", min_mm=0.5))
    assert result.passed is False
    assert result.value == 0.0
    assert result.detail is not None and "cube lies inside rod" in result.detail


def test_distance_inside_another_part_witnesses_a_point_in_both():
    """The pair a zero is read between is one point: on the inner part's
    surface and in the outer's material."""
    (result,) = evaluate(_cube_in_rod().assert_distance("cube", "rod", min_mm=0.5))
    assert result.witness_mm is not None
    on_a, on_b = result.witness_mm
    assert on_a == on_b
    assert all(_close(abs(c), 2.0) for c in on_a)


def test_distance_inside_another_part_is_labelled_on_a_pass():
    """A ``max_mm`` holds at 0, and the label is as true as on a fail."""
    (result,) = evaluate(_cube_in_rod().assert_distance("cube", "rod", max_mm=3.0))
    assert result.passed
    assert result.value == 0.0
    assert result.detail == "cube lies inside rod"


def test_distance_grow_is_taken_off_the_zero_of_a_part_inside_another():
    (result,) = evaluate(
        _cube_in_rod().assert_distance("cube", "rod", min_mm=0.5, grow_a_mm=0.25)
    )
    assert result.passed is False
    assert result.value is not None and _close(result.value, -0.25)


def test_distance_stays_positive_for_a_part_in_another_parts_cavity():
    """A ball in a hollow shell's void is clear of its material: 6 mm
    from the Ø4 ball to the R8 inner wall."""
    a = (
        Assembly()
        .with_part("ball", Sphere(2))
        .with_part("hollow", Part([Sphere(10) - Sphere(8)]))
        .assert_distance("ball", "hollow", min_mm=0.5)
        .assert_distance("hollow", "ball", min_mm=0.5)
    )
    results = evaluate(a)
    assert [r.passed for r in results] == [True, True]
    assert all(
        r.value is not None and _close(r.value, 6.0) and r.detail is None
        for r in results
    )


def test_distance_reads_zero_when_one_solid_of_several_is_inside():
    """Each solid is classified on its own: the detached one out at
    x=50 says nothing for the one in the rod."""
    two = Part([Box(4, 4, 4).moved(Location((50, 0, 0))), Box(4, 4, 4)])
    a = (
        Assembly()
        .with_part("two", two)
        .with_part("rod", Cylinder(4.0, 60.0))
        .assert_distance("two", "rod", min_mm=0.5)
        .assert_distance("rod", "two", min_mm=0.5)
    )
    results = evaluate(a)
    assert [r.passed for r in results] == [False, False]
    assert all(r.value == 0.0 for r in results)
    assert all("a solid of two lies inside rod" in (r.detail or "") for r in results)


def test_distance_reads_zero_inside_one_solid_of_several():
    rods = Part([Cylinder(4.0, 60.0).moved(Location((50, 0, 0))), Cylinder(4.0, 60.0)])
    a = (
        Assembly()
        .with_part("cube", Box(4, 4, 4))
        .with_part("rods", rods)
        .assert_distance("cube", "rods", min_mm=0.5)
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert result.value == 0.0
    assert result.detail is not None and "cube lies inside rods" in result.detail


def test_distance_is_unchanged_for_a_part_in_anothers_bounding_box_only():
    """A ring's hole: the cube sits within the ring's box and outside
    its material, its corners sqrt(2) from the axis of an R8 hole."""
    a = (
        Assembly()
        .with_part("cube", Box(2, 2, 2))
        .with_part("ring", Torus(10, 2))
        .assert_distance("cube", "ring", min_mm=0.5)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.value is not None and _close(result.value, 8 - math.sqrt(2))
    assert result.detail is None


def test_distance_is_unchanged_for_disjoint_and_touching_parts():
    apart, touching = (
        evaluate(_boxes(at).assert_distance("a", "b", max_mm=20))[0]
        for at in ((20, 0, 0), (10, 0, 0))
    )
    assert apart.value is not None and _close(apart.value, 10.0)
    assert apart.detail is None
    assert apart.witness_mm is not None
    assert _close(apart.witness_mm[0][0], 5.0) and _close(apart.witness_mm[1][0], 15.0)
    assert touching.value == 0.0 and touching.detail is None


def test_distance_does_not_read_a_touching_part_as_inside_on_solver_noise():
    """Flush cubes a rounding error apart: ``b``'s corner rests on
    ``a``'s face, which is on its boundary, not in its material."""
    (result,) = evaluate(_boxes((10 + 1e-12, 0, 0)).assert_distance("a", "b", max_mm=1))
    assert result.passed
    assert result.value is not None and 0.0 < result.value < 1e-9
    assert result.detail is None


def _open_box(size: float) -> Part:
    """The six faces of a cube as a closed shell: no solid, so no
    material and no inside."""
    return Part([Shell(Box(size, size, size).faces())])


def test_distance_reads_zero_for_a_surface_inside_a_solid():
    a = (
        Assembly()
        .with_part("skin", _open_box(4))
        .with_part("rod", Cylinder(4.0, 60.0))
        .assert_distance("skin", "rod", min_mm=0.5)
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert result.value == 0.0
    assert "a face of skin lies inside rod" in (result.detail or "")


def test_distance_stays_positive_for_a_part_enclosed_by_a_surface():
    """A surface bounds no material, so nothing is inside it: the ball
    is 18 mm from the shell around it."""
    a = (
        Assembly()
        .with_part("ball", Sphere(2))
        .with_part("skin", _open_box(40))
        .assert_distance("ball", "skin", min_mm=0.5)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.value is not None and _close(result.value, 18.0)
    assert result.detail is None


def test_distance_max_bound_fails_when_too_far():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_distance("a", "b", max_mm=5)
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert "above max" in result.detail
    assert abs(result.value - 10.0) < 1e-6


def test_distance_min_max_band_expresses_close_but_not_touching():
    a = (
        Assembly()
        .with_part("gear", _cube())
        .with_part("pinion", _cube(), location=Location((10.2, 0, 0)))
        .assert_distance("gear", "pinion", min_mm=0.15, max_mm=0.25)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert abs(result.value - 0.2) < 1e-6


def test_distance_along_measures_directed_gap():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((0, 0, 20)))
        .assert_distance("a", "b", along="Z", min_mm=5)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert abs(result.value - 10.0) < 1e-6


def test_distance_along_is_negative_when_projections_overlap():
    # Euclidean gap is 2 mm, but the Z projections coincide entirely.
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((12, 0, 0)))
        .assert_distance("a", "b", along="Z", min_mm=1)
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert abs(result.value - (-10.0)) < 1e-6


def test_distance_to_plane_directed():
    from build123d import Plane

    a = (
        Assembly()
        .with_part("ramp", _cube(), location=Location((0, 0, 20)))
        .assert_distance("ramp", Plane.XY.offset(5), along="-Z", min_mm=5)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert abs(result.value - 10.0) < 1e-6


def test_distance_to_plane_undirected_is_zero_when_crossing():
    from build123d import Plane

    a = Assembly().with_part("a", _cube()).assert_distance("a", Plane.XY, min_mm=1)
    (result,) = evaluate(a)
    assert result.passed is False
    assert result.value == 0.0


def test_distance_grow_measures_from_offset_surface():
    a = (
        Assembly()
        .with_part("pinion", _cube())
        .with_part("rails", _cube(), location=Location((20, 0, 0)))
        .assert_distance("pinion", "rails", min_mm=1, grow_a_mm=3)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert abs(result.value - 7.0) < 1e-6


def test_distance_against_absent_part_is_skipped():
    a = Assembly().with_part("a", _cube()).assert_distance("a", "bolt", min_mm=1)
    (result,) = evaluate(a)
    assert result.passed is None
    assert "bolt" in result.detail


def test_distance_to_plane_with_absent_part_is_skipped():
    from build123d import Plane

    a = Assembly().with_part("a", _cube()).assert_distance("ghost", Plane.XY, min_mm=1)
    (result,) = evaluate(a)
    assert result.passed is None
    assert "ghost" in result.detail


def test_distance_requires_at_least_one_bound():
    import pytest

    with pytest.raises(ValueError, match="min_mm and/or max_mm"):
        Assembly().with_part("a", _cube()).assert_distance("a", "b")


def test_distance_plane_along_must_be_parallel_to_normal():
    import pytest
    from build123d import Plane

    with pytest.raises(ValueError, match="parallel to the plane normal"):
        Assembly().with_part("a", _cube()).assert_distance(
            "a", Plane.XY, along="X", min_mm=1
        )


def test_distance_auto_name_carries_pair_axis_and_bounds():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_distance("a", "b", along="-Z", min_mm=1, max_mm=2)
    )
    name = evaluate(a)[0].name
    assert name == "distance:a/b@-Z>=1<=2"


def test_distance_auto_name_carries_a_vector_axis():
    a = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((0, 0, 20)))
        .assert_distance("a", "b", along=(0, 0, 1), min_mm=1)
    )
    name = evaluate(a)[0].name
    assert name == "distance:a/b@(0.0, 0.0, 1.0)>=1"


# --- assert_scalar ------------------------------------------------------


def test_scalar_claim_passes_within_bound_and_records_value():
    a = Assembly().assert_scalar("slide_margin", 0.5, ge=0.35)
    (result,) = evaluate(a)
    assert result.passed
    assert result.value == 0.5
    assert result.detail is None


def test_scalar_claim_fails_below_ge_with_context():
    a = Assembly().assert_scalar(
        "slide_margin", 0.3, ge=0.35, detail="µ_s budget, ABS on PLA"
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert "below ge" in result.detail
    assert "µ_s budget" in result.detail


def test_scalar_claim_without_bounds_is_a_recorder():
    a = Assembly().assert_scalar("ratio", 3.75, detail="belt reduction")
    (result,) = evaluate(a)
    assert result.passed
    assert result.value == 3.75
    assert result.detail == "belt reduction"


# --- sub-assembly assertion propagation ---------------------------------


def test_subassembly_assertions_evaluate_qualified_in_composed_run():
    unit = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((20, 0, 0)))
        .assert_distance("a", "b", min_mm=5)
    )
    top = Assembly().with_subassembly("u", unit, location=Location((0, 0, 50)))
    (result,) = evaluate(top)
    assert result.passed
    assert result.name == "u.distance:a/b>=5"


def test_subassembly_plane_target_tracks_placement():
    # Declared once in the unit's frame; the same claim must hold when
    # the unit is placed elsewhere, because the plane moves with it.
    unit = (
        Assembly()
        .with_part("ramp", _cube())
        .assert_distance("ramp", Plane.XY.offset(-10), along="-Z", min_mm=5)
    )
    (standalone,) = evaluate(unit)
    top = Assembly().with_subassembly("m05", unit, location=Location((0, 0, 100)))
    (composed,) = evaluate(top)
    assert standalone.passed and composed.passed
    assert abs(standalone.value - composed.value) < 1e-6
    assert composed.name == "m05." + standalone.name


@pytest.mark.parametrize("turn_deg", [90, 180])
def test_subassembly_directed_distance_turns_with_placement(turn_deg: float):
    # A direction is declared in the unit's frame, like a datum plane:
    # placed turned, the gap is still measured along the unit's own X.
    unit = (
        Assembly()
        .with_part("a", _cube())
        .with_part("b", _cube(), location=Location((15, 0, 0)))
        .assert_distance("a", "b", along="X", min_mm=5, max_mm=5)
        .assert_distance("a", Plane.YZ.offset(10), along="X", min_mm=5, max_mm=5)
    )
    top = Assembly().with_subassembly(
        "u", unit, location=Location((30, 0, 0), (0, 0, turn_deg))
    )
    results = evaluate(top)
    assert all(r.passed for r in results)
    assert [r.value for r in results] == pytest.approx([5.0, 5.0])


def test_subassembly_contact_assertions_qualify_when_composed():
    unit = (
        Assembly()
        .with_part("foot", _cube())
        .with_part("rail", _cube(), location=Location((10, 0, 0)))
        .assert_tangent_contact("foot", "rail")
    )
    top = Assembly().with_subassembly("u", unit, location=Location((0, 0, 50)))
    (result,) = evaluate(top)
    assert result.passed
    assert result.name == "u.tangent_contact:foot/rail"


def test_subassembly_detail_only_assertion_skips_when_composed():
    unit = Assembly().with_part("a", _cube()).assert_distance("a", "bolt", min_mm=0.2)
    top = Assembly().with_subassembly("u", unit)
    (result,) = evaluate(top)
    assert result.passed is None
    assert "u.bolt" in result.detail


# --- bound-comparison epsilon -------------------------------------------


def test_distance_bound_tolerates_solver_noise():
    # The common consumer pattern: geometry placed *from* the bound
    # constant, so measured == bound ± solver noise (1e-14 boolean
    # noise, ~1e-7 bbox slop observed in the field).
    a = (
        Assembly()
        .with_part("gear", _cube())
        .with_part("pinion", _cube(), location=Location((10.2, 0, 0)))
        .assert_distance("gear", "pinion", min_mm=0.2 + 1e-9)
    )
    (result,) = evaluate(a)
    assert result.passed


def test_distance_epsilon_does_not_mask_real_violations():
    a = (
        Assembly()
        .with_part("gear", _cube())
        .with_part("pinion", _cube(), location=Location((10.2, 0, 0)))
        .assert_distance("gear", "pinion", min_mm=0.21)
    )
    (result,) = evaluate(a)
    assert result.passed is False


def test_distance_max_bound_tolerates_solver_noise():
    a = (
        Assembly()
        .with_part("gear", _cube())
        .with_part("pinion", _cube(), location=Location((10.2, 0, 0)))
        .assert_distance("gear", "pinion", max_mm=0.2 - 1e-9)
    )
    (result,) = evaluate(a)
    assert result.passed


def test_scalar_bound_tolerates_float_noise():
    a = Assembly().assert_scalar("margin", 0.2 - 1e-9, ge=0.2)
    (result,) = evaluate(a)
    assert result.passed


def test_scalar_epsilon_does_not_mask_real_violations():
    a = Assembly().assert_scalar("margin", 0.19, ge=0.2)
    (result,) = evaluate(a)
    assert result.passed is False


# --- Phased contact (assert_allowed_contact during=) ---------------------


def _lifter(angle_deg: float, window=None):
    """A cube on a Z revolute joint at the origin, clear of a fixed
    cube at 0deg and fully overlapping it at 90deg."""
    arm = Assembly().with_part("arm", _cube(), location=Location((20, 0, 0)))
    a = (
        Assembly()
        .with_part("post", _cube(), location=Location((0, 20, 0)))
        .with_subassembly(
            "swing", arm, joint=RevoluteJoint(axis=Axis.Z, angle_deg=angle_deg)
        )
    )
    return a.assert_allowed_contact(
        "post", "swing.arm", max_overlap_mm3=2000, during=window
    )


def test_phased_contact_passes_inside_its_window():
    a = _lifter(90, JointWindow("swing", 80, 100))
    (result,) = evaluate(a)
    assert result.passed
    assert result.value > 0


def test_phased_contact_fails_for_the_same_overlap_outside_its_window():
    a = _lifter(90, JointWindow("swing", 0, 10))
    (result,) = evaluate(a)
    assert result.passed is False
    assert "contact declared only during" in result.detail
    assert "swing [0, 10]deg" in result.detail


def test_phased_contact_passes_outside_its_window_when_parts_are_clear():
    a = _lifter(0, JointWindow("swing", 80, 100))
    (result,) = evaluate(a)
    assert result.passed


def test_phased_contact_without_a_window_is_blind_to_the_angle():
    """The unphased form is the pre-existing behaviour: the band alone
    decides, at every angle."""
    assert evaluate(_lifter(90))[0].passed
    assert evaluate(_lifter(0))[0].passed


def test_phased_contact_skips_when_the_joint_is_absent_from_this_run():
    a = (
        Assembly()
        .with_part("post", _cube())
        .with_part("arm", _cube(), location=Location((5, 0, 0)))
        .assert_allowed_contact(
            "post", "arm", max_overlap_mm3=2000, during=JointWindow("swing")
        )
    )
    (result,) = evaluate(a)
    assert result.passed is None
    assert "joint absent" in result.detail
    assert result.skipped == "absent_joint"


def test_phased_contact_window_qualifies_into_a_parent_frame():
    unit = _lifter(90, JointWindow("swing", 80, 100))
    parent = Assembly().with_subassembly("m03", unit)
    (result,) = evaluate(parent)
    assert result.passed
    assert result.name.startswith("m03.")


def test_phased_contact_name_records_the_window():
    a = _lifter(90, JointWindow("swing", 80, 100))
    assert "swing [80, 100]deg" in evaluate(a)[0].name


# --- during= on every part-referencing kind (Phased) ---------------------


def _swung(angle_deg: float) -> Assembly:
    """``_lifter``'s geometry with no claim declared: clear at 0deg,
    fully overlapping at 90deg."""
    arm = Assembly().with_part("arm", _cube(), location=Location((20, 0, 0)))
    return (
        Assembly()
        .with_part("post", _cube(), location=Location((0, 20, 0)))
        .with_subassembly(
            "swing", arm, joint=RevoluteJoint(axis=Axis.Z, angle_deg=angle_deg)
        )
    )


def test_phased_requirement_lapses_outside_its_window():
    a = _swung(90).assert_no_interference(
        "post", "swing.arm", during=JointWindow("swing", 0, 10)
    )
    (result,) = evaluate(a)
    assert result.passed is None
    assert result.skipped == "out_of_phase"
    assert "swing [0, 10]deg" in result.detail
    assert "swing at 90deg" in result.detail


def test_phased_requirement_holds_inside_its_window():
    a = _swung(90).assert_no_interference(
        "post", "swing.arm", during=JointWindow("swing", 80, 100)
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert result.skipped is None


def test_phased_requirement_skips_on_an_absent_joint():
    a = _swung(0).assert_distance(
        "post", "swing.arm", min_mm=1, during=JointWindow("nope", 0, 10)
    )
    (result,) = evaluate(a)
    assert result.skipped == "absent_joint"
    assert "nope" in result.detail


def test_phased_requirement_with_an_absent_part_reports_the_part():
    """Absence is the same at every pose; the phase is not. Reporting
    the phase first would hide a typo'd part name behind a skip class
    that reads as expected."""
    a = _swung(90).assert_no_interference(
        "post", "swing.bolt", during=JointWindow("swing", 0, 10)
    )
    (result,) = evaluate(a)
    assert result.skipped == "absent_part"


def _two_jointed(swing_deg: float, gate_deg: float) -> Assembly:
    gate = Assembly().with_part("flag", _cube(2), location=Location((0, 0, 50)))
    return _swung(swing_deg).with_subassembly(
        "gate", gate, joint=RevoluteJoint(axis=Axis.Z, angle_deg=gate_deg)
    )


def test_phase_of_several_windows_needs_every_one():
    during = (JointWindow("swing", 80, 100), JointWindow("gate", 0, 5))

    def result(gate_deg):
        a = _two_jointed(90, gate_deg).assert_no_interference(
            "post", "swing.arm", during=during
        )
        return evaluate(a)[0]

    assert result(0).passed is False
    assert result(30).skipped == "out_of_phase"


def test_phased_distance_records_its_value_in_phase():
    a = _swung(0).assert_distance(
        "post", "swing.arm", min_mm=1, during=JointWindow("swing", 0, 10)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.value == pytest.approx(200**0.5)


def test_phase_is_part_of_an_auto_name():
    a = _swung(0).assert_no_interference(
        "post", "swing.arm", during=JointWindow("swing", 0, 10)
    )
    assert evaluate(a)[0].name == "no_interference:post/swing.arm@swing [0, 10]deg"


def test_phased_requirement_qualifies_into_a_parent_frame():
    unit = _swung(90).assert_no_interference(
        "post", "swing.arm", during=JointWindow("swing", 80, 100)
    )
    (result,) = evaluate(Assembly().with_subassembly("m03", unit))
    assert result.name.startswith("m03.")
    assert result.passed is False


def test_out_of_phase_permission_yields_to_one_in_phase():
    """Phased permissions on one pair partition the motion: "may touch
    lightly near rest" does not forbid the contact another claim
    declares for the raised phase."""
    a = (
        _swung(90)
        .assert_allowed_contact(
            "post",
            "swing.arm",
            max_overlap_mm3=5,
            during=JointWindow("swing", 0, 10),
        )
        .assert_allowed_contact(
            "post",
            "swing.arm",
            max_overlap_mm3=2000,
            during=JointWindow("swing", 80, 100),
        )
    )
    near_rest, raised = evaluate(a)
    assert near_rest.skipped == "out_of_phase"
    assert raised.passed


def test_permissions_all_out_of_phase_forbid_the_contact():
    a = (
        _swung(90)
        .assert_allowed_contact(
            "post",
            "swing.arm",
            max_overlap_mm3=5,
            during=JointWindow("swing", 0, 10),
        )
        .assert_allowed_contact(
            "post",
            "swing.arm",
            max_overlap_mm3=2000,
            during=JointWindow("swing", 20, 30),
        )
    )
    assert [r.passed for r in evaluate(a)] == [False, False]


def test_group_claims_take_a_phase():
    a = _swung(90).assert_no_interference_between(
        ("post",), "swing", during=JointWindow("swing", 0, 10)
    )
    (result,) = evaluate(a)
    assert result.skipped == "out_of_phase"


def test_phased_group_pair_still_yields_to_a_declared_contact():
    a = (
        _swung(90)
        .assert_no_interference_between(
            ("post",), "swing", during=JointWindow("swing", 0, 10)
        )
        .assert_allowed_contact("post", "swing.arm", max_overlap_mm3=2000)
    )
    assert [r.name for r in evaluate(a)] == ["allowed_contact:post/swing.arm<=2000"]


# --- assert_solid_count -------------------------------------------------


def _two_bodies():
    with BuildPart() as p, Locations((0, 0, 0), (30, 0, 0)):
        Box(10, 10, 10)
    return p.part


def test_solid_count_passes_and_carries_the_count():
    a = Assembly().with_part("body", _cube()).assert_solid_count("body", eq=1)
    (result,) = evaluate(a)
    assert result.name == "solid_count:body"
    assert result.passed
    assert result.value == 1.0
    assert result.detail is None


def test_solid_count_fails_on_a_severed_part():
    a = Assembly().with_part("body", _two_bodies()).assert_solid_count("body", eq=1)
    (result,) = evaluate(a)
    assert result.passed is False
    assert result.value == 2.0
    assert "2 solids" in result.detail and "expected 1" in result.detail


def test_solid_count_declares_an_intended_multi_solid_part():
    a = Assembly().with_part("band", _two_bodies()).assert_solid_count("band", eq=2)
    assert evaluate(a)[0].passed


def test_solid_count_is_skipped_for_an_absent_part():
    (result,) = evaluate(Assembly().assert_solid_count("body", eq=1))
    assert result.passed is None
    assert result.skipped == "absent_part"


def test_solid_count_is_qualified_into_a_parent():
    unit = Assembly().with_part("body", _two_bodies()).assert_solid_count("body", eq=1)
    top = Assembly().with_subassembly("unit", unit, location=Location((0, 0, 50)))
    (result,) = evaluate(top)
    assert result.name == "unit.solid_count:body"
    assert result.passed is False


def test_solid_count_detail_is_a_failure_hypothesis_so_a_pass_stays_silent():
    """Unlike ``assert_scalar``'s detail, which labels a value and is as
    true on a pass, this one explains a severance — on a green ``eq=2``
    it would read as a report of the failure it is green about."""
    hint = "above 1 the glow band has cut something off — check the five bridges"
    ok = Assembly().with_part("body", _cube()).assert_solid_count("body", detail=hint)
    assert evaluate(ok)[0].detail is None
    parted = (
        Assembly()
        .with_part("band", _two_bodies())
        .assert_solid_count("band", eq=2, detail="fewer means the bridges are gone")
    )
    assert evaluate(parted)[0].detail is None
    cut = (
        Assembly()
        .with_part("body", _two_bodies())
        .assert_solid_count("body", detail=hint)
    )
    assert evaluate(cut)[0].detail == f"2 solids, expected 1; {hint}"


# --- keep-out -----------------------------------------------------------


def _plate() -> Assembly:
    # A 10 mm cube at the origin: its top face is at z = 5.
    return Assembly().with_part("plate", _cube(), location=Location((0, 0, 0)))


def _corridor(bottom_z: float):
    # A 4×4×10 driver corridor standing on z = bottom_z over the plate.
    return Pos(0, 0, bottom_z + 5) * Box(4, 4, 10)


def test_a_keepout_clear_by_its_margin_passes_and_records_the_distance():
    (result,) = evaluate(
        _plate().assert_clear_of("plate", _corridor(10), name="m4_drop_in", min_mm=2)
    )
    assert result.name == "clear_of:m4_drop_in>=2"
    assert result.passed
    assert result.value == pytest.approx(5.0)
    assert result.measured == 1


def test_a_keepout_closer_than_its_margin_fails_with_a_witness():
    (result,) = evaluate(
        _plate().assert_clear_of("plate", _corridor(10), name="m4", min_mm=6.0)
    )
    assert result.passed is False
    assert result.detail.startswith(
        "1 of 1 parts: plate distance 5.0000mm below min 6.0mm at ("
    )
    assert result.detail.endswith(", 5.00)")


def test_any_overlap_fails_even_at_a_zero_margin():
    (result,) = evaluate(_plate().assert_clear_of("plate", _corridor(2), name="m4"))
    assert result.passed is False
    assert result.value == 0.0
    assert result.detail.startswith(
        "1 of 1 parts: plate overlaps the keep-out by 48.0000mm^3 centred at ("
    )


def test_touching_a_keepout_passes_at_a_zero_margin():
    (result,) = evaluate(_plate().assert_clear_of("plate", _corridor(5), name="m4"))
    assert result.passed
    assert result.value == pytest.approx(0.0)


def _rig() -> Assembly:
    # From the corridor (|x|, |y| <= 2): the skirt 23 mm off, the bowl 33.
    rig = (
        Assembly()
        .with_part("sector", _cube(), location=Location((0, 0, 0)))
        .with_part("skirt", _cube(), location=Location((30, 0, 0)))
        .with_part("bowl", _cube(), location=Location((0, 40, 0)))
    )
    return Assembly().with_subassembly("rig", rig)


def test_a_keepout_claim_is_one_result_reading_its_nearest_part():
    # The corridor starts inside the sector it drills.
    (result,) = evaluate(
        _rig().assert_clear_of(
            "rig", _corridor(2), name="driver", excluding=["rig.sector"]
        )
    )
    assert result.name == "clear_of:driver>=0"
    assert result.passed
    assert result.value == pytest.approx(23.0)
    assert result.detail == "nearest of 2: rig.skirt at 23.0000mm"
    assert result.measured == 2  # the excluded sector is not measured


def test_a_failing_keepout_claim_lists_every_failing_part_and_only_those():
    (result,) = evaluate(
        _rig().assert_clear_of("rig", _corridor(2), name="driver", min_mm=25.0)
    )
    assert result.passed is False
    assert result.value == 0.0
    assert result.measured == 3
    sector, skirt = result.detail.split("; ")
    assert sector.startswith(
        "2 of 3 parts: rig.sector overlaps the keep-out by 48.0000mm^3"
    )
    assert skirt.startswith("rig.skirt distance 23.0000mm below min 25.0mm at (")
    assert "rig.bowl" not in result.detail


def _read_parts(a: Assembly, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    read: list[str] = []
    real = assertions._reading  # pyright: ignore[reportPrivateUsage, reportUnknownVariableType, reportUnknownMemberType] — the one per-part reading; its keepout is typed Shape[Unknown]

    def spy(part: str, shape: Part, keepout: Part, seat: Plane | None):
        read.append(part)
        return real(part, shape, keepout, seat)

    monkeypatch.setattr(assertions, "_reading", spy)
    evaluate(a)
    return read


def test_a_part_whose_box_is_past_the_nearest_reading_is_not_measured(
    monkeypatch: pytest.MonkeyPatch,
):
    # The bowl's box is 33 mm off, past the skirt's 23 mm: it can be neither
    # the nearest nor a failure.
    a = _rig().assert_clear_of("rig", _corridor(2), name="d", excluding=["rig.sector"])  # pyright: ignore[reportUnknownMemberType] — keepout is typed Shape[Unknown]
    assert _read_parts(a, monkeypatch) == ["rig.skirt"]


def test_a_part_whose_box_is_inside_the_margin_is_measured(
    monkeypatch: pytest.MonkeyPatch,
):
    # The sector overlaps, so the nearest reading is 0; the skirt's 23 mm box
    # is still read because min_mm = 25 is above it.
    a = _rig().assert_clear_of("rig", _corridor(2), name="d", min_mm=25.0)  # pyright: ignore[reportUnknownMemberType] — keepout is typed Shape[Unknown]
    assert _read_parts(a, monkeypatch) == ["rig.sector", "rig.skirt"]


def test_no_part_is_skipped_before_a_distance_is_known():
    # The clamp's block sits wholly on the seat side, so it has no reading;
    # the post 21 mm off must still be read to give the claim its value.
    a = (
        _clamp(None)
        .with_part("post", Box(10, 10, 10), location=Location((0, 30, 12)))
        .assert_clear_of(["clamp", "post"], BOLT_CORRIDOR, name="m4", seat=Plane.XY)  # pyright: ignore[reportUnknownMemberType] — keepout is typed Shape[Unknown]
    )
    (result,) = evaluate(a)
    assert result.detail == "nearest of 2: post at 21.0000mm"


def test_a_tie_for_nearest_names_the_part_declared_first():
    # Both are 23 mm off, but the turned cube's box is nearer (18 mm), so it
    # is read first: the claim still names the part declared first.
    d = 2 + 28 / math.sqrt(2)
    a = (
        Assembly()
        .with_part("zed", Box(10, 10, 10), location=Location((30, 0, 0)))
        .with_part(
            "abe", Rot(0, 0, 45) * Box(10, 10, 10), location=Location((-d, -d, 0))
        )
        .assert_clear_of(["zed", "abe"], _corridor(2), name="d")  # pyright: ignore[reportUnknownMemberType] — keepout is typed Shape[Unknown]
    )
    (result,) = evaluate(a)
    assert result.detail == "nearest of 2: zed at 23.0000mm"


def test_a_keepout_claim_naming_an_absent_part_skips_whole():
    (result,) = evaluate(
        _plate().assert_clear_of(["plate", "ghost"], _corridor(10), name="m4")
    )
    assert result.passed is None
    assert result.skipped == "absent_part"
    assert result.measured is None
    assert "ghost" in result.detail


def test_a_keepout_rides_the_placement_of_the_assembly_that_declares_it():
    unit = _plate().assert_clear_of("plate", _corridor(10), name="m4", min_mm=5)
    (result,) = evaluate(
        Assembly().with_subassembly("unit", unit, location=Location((100, 0, 0)))
    )
    assert result.name == "unit.clear_of:m4>=5"
    assert result.passed
    assert result.value == pytest.approx(5.0)


def test_a_keepout_that_selects_no_part_is_an_error():
    with pytest.raises(ValueError, match="no part left"):
        _plate().assert_clear_of("plate", _corridor(10), name="m4", excluding=["plate"])


def _two_units() -> Assembly:
    # The corridor drills the sector; the skirt stands 23 mm off it.
    rig = Assembly().with_part("sector", Box(10, 10, 10))
    far = Assembly().with_part("skirt", Box(10, 10, 10), location=Location((30, 0, 0)))
    return Assembly().with_subassembly("rig", rig).with_subassembly("far", far)


def test_excluding_a_subassembly_drops_every_part_under_it():
    (result,) = evaluate(
        _two_units().assert_clear_of(  # pyright: ignore[reportUnknownMemberType] — keepout is typed Shape[Unknown]
            ["rig", "far"], _corridor(2), name="d", excluding=["rig"]
        )
    )
    assert result.passed
    assert result.value is not None and abs(result.value - 23.0) < 1e-6
    assert result.measured == 1


@pytest.mark.parametrize("entry", ["rig.sectr", "far.skirt"])
def test_excluding_an_entry_that_names_no_held_part_is_an_error(entry: str):
    # A typo, and a real part the claim does not hold: either one,
    # accepted, would drop nothing and say nothing.
    with pytest.raises(ValueError, match=f"excluding {entry} names no part"):
        _two_units().assert_clear_of(  # pyright: ignore[reportUnknownMemberType] — keepout is typed Shape[Unknown]
            "rig", _corridor(2), name="d", excluding=[entry]
        )


def test_an_inline_keepout_needs_a_name():
    with pytest.raises(ValueError, match="name"):
        _plate().assert_clear_of("plate", _corridor(10))


# --- named keep-outs ----------------------------------------------------


def _unit_with_zone() -> Assembly:
    # The keep-out is known here; the part it must clear is not.
    return Assembly().with_keepout("reach", _corridor(10))


def test_a_named_keepout_is_declared_low_and_held_high():
    top = (
        _plate()
        .with_subassembly("unit", _unit_with_zone(), location=Location((0, 0, 3)))
        .assert_clear_of("plate", "unit.reach", min_mm=7)
    )
    (result,) = evaluate(top)
    assert result.name == "clear_of:unit.reach>=7"
    assert result.passed
    assert result.value == pytest.approx(8.0)


def test_a_named_keepout_rides_every_level_above_the_one_that_asserts():
    mid = (
        _plate()
        .with_subassembly("unit", _unit_with_zone())
        .assert_clear_of("plate", "unit.reach", min_mm=5)
    )
    (result,) = evaluate(
        Assembly().with_subassembly("mid", mid, location=Location((100, 0, 0)))
    )
    assert result.name == "mid.clear_of:unit.reach>=5"
    assert result.passed
    assert result.value == pytest.approx(5.0)


def test_a_named_keepout_path_is_checked_where_it_is_asserted():
    with pytest.raises(KeyError, match="reahc"):
        _plate().with_subassembly("unit", _unit_with_zone()).assert_clear_of(
            "plate", "unit.reahc"
        )


def test_a_keepout_name_is_one_segment_and_unique_at_its_level():
    with pytest.raises(ValueError, match="'.'"):
        Assembly().with_keepout("a.b", _corridor(10))
    with pytest.raises(ValueError, match="duplicate"):
        _unit_with_zone().with_keepout("reach", _corridor(10))


def test_a_named_keepout_carries_its_own_seat():
    with pytest.raises(ValueError, match="seat"):
        _plate().with_subassembly("unit", _unit_with_zone()).assert_clear_of(
            "plate", "unit.reach", seat=Plane.XY
        )


# --- seated keep-outs ---------------------------------------------------
#
# A clamp block whose top face (z = 0) is a bolt's seat, with a Ø4.5 bore
# under it, and a collar wall rising from the seat around a Ø8 × 24
# drop-in corridor standing on it. The collar's inner radius is `wall_r`,
# so its clearance from the corridor is wall_r - 4, exactly.


def _clamp(wall_r: float | None) -> Assembly:
    block = Pos(0, 0, -5) * Box(20, 20, 10) - Pos(0, 0, -5) * Cylinder(2.25, 10)
    body = (
        block
        if wall_r is None
        else block
        + (
            Pos(0, 0, 5) * Cylinder(wall_r + 2, 10)
            - Pos(0, 0, 5) * Cylinder(wall_r, 10)
        )
    )
    return Assembly().with_part("clamp", body)


BOLT_CORRIDOR = Pos(0, 0, 12) * Cylinder(4, 24)


def test_a_seated_keepout_reads_the_clearance_past_its_seat():
    (result,) = evaluate(
        _clamp(4.5).assert_clear_of(
            "clamp", BOLT_CORRIDOR, name="m4", seat=Plane.XY, min_mm=0.5
        )
    )
    assert result.passed
    assert result.value == pytest.approx(0.5, abs=1e-6)


def test_without_its_seat_the_same_keepout_reads_zero():
    (result,) = evaluate(_clamp(4.5).assert_clear_of("clamp", BOLT_CORRIDOR, name="m4"))
    assert result.passed
    assert result.value == pytest.approx(0.0, abs=1e-6)


def test_a_seated_keepout_fails_a_wall_inside_its_margin():
    (result,) = evaluate(
        _clamp(4.3).assert_clear_of(
            "clamp", BOLT_CORRIDOR, name="m4", seat=Plane.XY, min_mm=0.5
        )
    )
    assert result.passed is False
    assert result.value == pytest.approx(0.3, abs=1e-6)
    assert "clamp distance 0.3000mm below min 0.5mm" in result.detail


def test_a_seat_does_not_excuse_an_overlap():
    (result,) = evaluate(
        _clamp(3.5).assert_clear_of("clamp", BOLT_CORRIDOR, name="m4", seat=Plane.XY)
    )
    assert result.passed is False
    assert result.value == 0.0
    assert "clamp overlaps the keep-out" in result.detail


def test_a_part_wholly_on_the_seat_side_has_no_reading():
    (result,) = evaluate(
        _clamp(None).assert_clear_of(
            "clamp", BOLT_CORRIDOR, name="m4", seat=Plane.XY, min_mm=0.5
        )
    )
    assert result.passed
    assert result.value is None
    assert result.detail == "none of the 1 selected parts has material past the seat"
    assert result.measured == 1


def test_a_named_seat_is_composed_with_its_keepout():
    # Turned onto its side and moved: an uncomposed seat would clip the
    # clamp along the wrong plane.
    unit = _clamp(4.5).with_keepout("m4", BOLT_CORRIDOR, seat=Plane.XY)
    top = (
        Assembly()
        .with_subassembly("unit", unit, location=Pos(50, 0, 0) * Rot(90, 0, 0))
        .assert_clear_of("unit", "unit.m4", min_mm=0.5)
    )
    (result,) = evaluate(top)
    assert result.passed
    assert result.value == pytest.approx(0.5, abs=1e-6)


def test_two_keepout_claims_under_one_name_at_one_level_are_an_error():
    # `khana diff` keys claims by name: a second one would shadow the first.
    a = (
        _plate()
        .with_part("other", _cube(), location=Location((30, 0, 0)))
        .assert_clear_of("plate", _corridor(10), name="m4")
    )
    with pytest.raises(ValueError, match="clear_of:m4>=0"):
        a.assert_clear_of("other", _corridor(10), name="m4")


# --- surface parts: overlap is undefined -----------------------------------


def _solid(size: float = 10) -> Part:
    return Box(size, size, size)


def _shell(size: float = 10) -> Part:
    """A part holding only a closed surface: it reports the volume it
    encloses, yet every boolean against it is empty."""
    return Part([Shell(Box(size, size, size).faces())])


def _into_cube() -> Assembly:
    """A shell sunk 8 mm into a cube — the overlap a solid would show."""
    return (
        Assembly()
        .with_part("cube", _solid())
        .with_part("skin", _shell(), location=Location((8, 0, 0)))
    )


_OVERLAP_CLAIMS: dict[str, Callable[[Assembly], Assembly]] = {
    "no_interference": lambda a: a.assert_no_interference("skin", "cube"),
    "interference": lambda a: a.assert_interference("skin", "cube"),
    "tangent": lambda a: a.assert_tangent_contact("skin", "cube"),
    "allowed": lambda a: a.assert_allowed_contact("skin", "cube", max_overlap_mm3=1e6),
    # build123d leaves Shape's type parameter unbound in this signature
    "clear_of": lambda a: a.assert_clear_of(  # pyright: ignore[reportUnknownMemberType]
        "skin", _solid().moved(Location((8, 0, 0))), name="corridor"
    ),
}


@pytest.mark.parametrize("kind", sorted(_OVERLAP_CLAIMS))
def test_an_overlap_claim_through_a_surface_fails_rather_than_reading_zero(kind: str):
    (result,) = evaluate(_OVERLAP_CLAIMS[kind](_into_cube()))
    assert result.passed is False
    assert result.detail is not None
    assert "surface" in result.detail and "skin" in result.detail


def test_a_solid_with_a_stray_surface_is_a_surface_for_overlap():
    """One solid, so the count looks healthy; the shell beside it is
    still invisible to every boolean."""
    mixed = Part([_solid(2).moved(Location((0, 0, 30))), Shell(_solid().faces())])
    a = (
        Assembly()
        .with_part("cube", _solid())
        .with_part("mixed", mixed, location=Location((8, 0, 0)))
        .assert_no_interference("mixed", "cube")
    )
    (result,) = evaluate(a)
    assert result.passed is False


def test_a_surface_still_has_a_distance():
    a = (
        Assembly()
        .with_part("cube", _solid())
        .with_part("skin", _shell(), location=Location((15, 0, 0)))
        .assert_distance("skin", "cube", min_mm=4.9)
    )
    (result,) = evaluate(a)
    assert result.passed
    assert result.value is not None and abs(result.value - 5.0) < 1e-9


def _folded() -> Part:
    """An outline that runs out and back along one line, extruded: one
    valid solid of volume 0. The kernel intersects this one with a box
    round it as the whole box."""
    outline = Wire.make_polygon(
        [Vector(0, 0), Vector(5, 0), Vector(8, 0), Vector(5, 0)], close=True
    )
    return Part([Solid.extrude(Face(outline), Vector(0, 0, 5))])


def _folded_in_cube(x: float) -> Assembly:
    return (
        Assembly()
        .with_part("cube", _solid(20))
        .with_part("skin", _folded(), location=Location((x, 0, 0)))
    )


_EMPTY_CLAIMS: dict[str, Callable[[Assembly], Assembly]] = {
    **{k: v for k, v in _OVERLAP_CLAIMS.items() if k != "clear_of"},
    # build123d leaves Shape's type parameter unbound in this signature
    "clear_of": lambda a: a.assert_clear_of(  # pyright: ignore[reportUnknownMemberType]
        "skin", _solid(20), name="corridor"
    ),
    "within": lambda a: a.assert_within("skin", "cube", along="Z"),
}


def test_a_folded_outline_is_a_valid_solid_of_no_volume():
    folded = _folded()
    assert folded.is_valid and len(folded.solids()) == 1
    assert folded.volume == 0.0


@pytest.mark.parametrize("kind", sorted(_EMPTY_CLAIMS))
@pytest.mark.parametrize("x", [0.0, 100.0])
def test_an_overlap_claim_through_an_empty_solid_fails(kind: str, x: float):
    """Inside the cube its boolean is the cube's whole 8000 mm³; apart
    from it, nothing. Neither is a reading of the part."""
    (result,) = evaluate(_EMPTY_CLAIMS[kind](_folded_in_cube(x)))
    assert result.passed is False
    assert result.detail is not None
    assert "zero volume" in result.detail and "skin" in result.detail


def test_a_solid_beside_an_empty_one_is_empty_for_overlap():
    mixed = Part([_solid(2).moved(Location((0, 0, 30))), *_folded().solids()])
    a = (
        Assembly()
        .with_part("cube", _solid(20))
        .with_part("mixed", mixed)
        .assert_no_interference("mixed", "cube")
    )
    (result,) = evaluate(a)
    assert result.passed is False


def test_solids_alone_are_untouched_by_the_surface_rule():
    a = (
        Assembly()
        .with_part("a", _solid())
        .with_part("b", _solid(), location=Location((8, 0, 0)))
        .assert_no_interference("a", "b")
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert result.detail == "interference volume 200.0000mm^3"


# --- footprint containment along an axis ------------------------------------


def _ring(r_in: float, r_out: float, height: float, z0: float) -> Part:
    """An annulus about Z standing on ``z = z0``."""
    ring = Cylinder(r_out, height) - Cylinder(r_in, height)
    return Part(ring.solids()).moved(Location((0, 0, z0 + height / 2)))


def _seated(ring: Part, seat: Part) -> Assembly:
    return (
        Assembly()
        .with_part("seat", seat)
        .with_part("ring", ring)
        .assert_within("ring", "seat", along="Z")
    )


def _footprint(ring: Part, seat: Part) -> tuple[bool | None, float, str | None]:
    (result,) = evaluate(_seated(ring, seat))
    assert result.value is not None
    return result.passed, result.value, result.detail


TURNTABLE = _ring(10, 20, 5, 10)  # ID 20, OD 40, on top of the seat


def test_a_ring_inside_a_wider_seat_is_within_and_records_zero():
    passed, value, detail = _footprint(TURNTABLE, _ring(9, 22, 10, 0))
    assert passed
    assert abs(value) < 1e-6
    assert detail is None


def test_a_ring_overhanging_the_seat_od_fails_with_the_sliver_volume():
    # seat OD 38: the sliver r 19..20, 5 high, is pi * (20^2 - 19^2) * 5
    passed, value, detail = _footprint(TURNTABLE, _ring(9, 19, 10, 0))
    assert passed is False
    assert abs(value - math.pi * 39 * 5) < 1e-3
    assert detail is not None and detail.startswith(
        f"ring outside seat's footprint along (0.00, 0.00, 1.00): {value:.4f}mm^3"
    )


def test_a_ring_reaching_inside_the_seat_id_fails_where_a_bbox_would_pass():
    # ring ID 16 against seat ID 18: the inner sliver r 8..9 is
    # pi * (9^2 - 8^2) * 5, though the ring's box sits inside the seat's
    passed, value, detail = _footprint(_ring(8, 20, 5, 10), _ring(9, 22, 10, 0))
    assert passed is False
    assert abs(value - math.pi * 17 * 5) < 1e-3
    assert detail is not None and "in 1 piece" in detail


def _rail_and_foot(foot_x0: float, along: str = "Z") -> Assembly:
    """A rail x 0..100, y -5..5, z 0..10, and a 20 x 6 x 4 foot resting
    on its top face starting at ``x = foot_x0``."""
    return (
        Assembly()
        .with_part("rail", Pos(50, 0, 5) * Box(100, 10, 10))
        .with_part("foot", Pos(foot_x0 + 10, 0, 12) * Box(20, 6, 4))
        .assert_within("foot", "rail", along=along)
    )


def test_a_foot_resting_on_the_rail_is_within_its_footprint():
    (result,) = evaluate(_rail_and_foot(40))
    assert result.name == "within:foot/rail@Z"
    assert result.passed
    assert result.value is not None and abs(result.value) < 1e-6


def test_a_foot_flush_with_the_rail_end_is_within():
    (result,) = evaluate(_rail_and_foot(80))
    assert result.passed


def test_a_foot_running_off_the_rail_end_fails_with_the_overhang():
    # 3 mm past x = 100: 3 x 6 x 4 = 72 mm^3, centred at (101.5, 0, 12)
    (result,) = evaluate(_rail_and_foot(83))
    assert result.passed is False
    assert result.value is not None and abs(result.value - 72.0) < 1e-6
    assert result.detail == (
        "foot outside rail's footprint along (0.00, 0.00, 1.00): "
        "72.0000mm^3 in 1 piece; largest centred at (101.50, 0.00, 12.00), "
        "spanning (100.00, -3.00, 10.00) to (103.00, 3.00, 14.00)"
    )
    assert result.witness_mm is None


def test_the_footprint_is_read_along_the_declared_axis():
    """Along X the rail's footprint is its 10 x 10 end; the foot stands
    above it, wholly outside, whatever its overhang."""
    (result,) = evaluate(_rail_and_foot(40, along="X"))
    assert result.name == "within:foot/rail@X"
    assert result.passed is False
    assert result.value is not None and abs(result.value - 480.0) < 1e-6


def test_an_unknown_axis_name_raises_at_the_call():
    with pytest.raises(ValueError, match="along='W'"):
        _rail_and_foot(40, along="W")


def test_the_axis_rides_the_declaring_unit_into_a_rotated_parent():
    """Declared along the unit's Z, where the foot rests within the rail.
    The parent turns the unit 90deg about X, so an axis left in the root
    frame would read the rail's side and fail."""
    a = Assembly().with_subassembly(
        "unit", _rail_and_foot(40), location=Location((0, 0, 0), (90, 0, 0))
    )
    (result,) = evaluate(a)
    assert result.name == "unit.within:foot/rail@Z"
    assert result.passed


def test_within_through_a_surface_fails_rather_than_reading_zero():
    a = (
        Assembly()
        .with_part("rail", Pos(50, 0, 5) * Box(100, 10, 10))
        .with_part("skin", _shell(), location=Location((120, 0, 0)))
        .assert_within("skin", "rail", along="Z")
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert result.detail is not None and "surface" in result.detail


def test_a_footprint_the_sweep_cannot_build_exactly_fails_naming_why():
    a = (
        Assembly()
        .with_part("donut", Torus(20, 5))
        .with_part("pin", Pos(20, 0, 0) * Box(2, 2, 2))
        .assert_within("pin", "donut", along="Z")
    )
    (result,) = evaluate(a)
    assert result.passed is False
    assert result.value is None
    assert result.detail is not None and "TORUS" in result.detail
