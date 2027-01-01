from pages.monitor import _rectangle_to_zone_percent


def test_rectangle_conversion_normalizes_reverse_drag_and_respects_scale():
    zone = _rectangle_to_zone_percent(
        {
            "left": 80,
            "top": 60,
            "width": -40,
            "height": -30,
            "scaleX": 1.5,
            "scaleY": 2,
        },
        canvas_width=200,
        canvas_height=100,
    )

    assert zone == {"x": 10.0, "y": 0.0, "width": 30.0, "height": 60.0}


def test_rectangle_conversion_removes_background_padding_and_clamps_to_image():
    zone = _rectangle_to_zone_percent(
        {"left": 10, "top": 5, "width": 100, "height": 80},
        canvas_width=120,
        canvas_height=100,
        background_fit={
            "natural_width": 100,
            "natural_height": 80,
            "scale_x": 1,
            "scale_y": 1,
            "offset_x": 10,
            "offset_y": 10,
        },
    )

    assert zone == {"x": 0.0, "y": 0.0, "width": 100.0, "height": 93.75}


def test_rectangle_conversion_rejects_empty_or_outside_rectangle():
    assert _rectangle_to_zone_percent(
        {"left": 10, "top": 10, "width": 0, "height": 20}, 100, 100
    ) is None
    assert _rectangle_to_zone_percent(
        {"left": 120, "top": 10, "width": 10, "height": 20}, 100, 100
    ) is None


def test_rectangle_conversion_rejects_missing_or_invalid_geometry():
    assert _rectangle_to_zone_percent({}, 100, 100) is None
    assert _rectangle_to_zone_percent(
        {"left": "invalid", "top": 0, "width": 10, "height": 10}, 100, 100
    ) is None
