"""多栏阅读顺序排序。

MVP 策略:单栏直接按 y 坐标排序;多栏识别留作占位,M2 接入版面分析模型。
"""

from __future__ import annotations

from typing import Any


def sort_reading_order(blocks: list[dict[str, Any]], *, multi_column: bool = False) -> list[dict[str, Any]]:
    """按阅读顺序排序 blocks。

    Args:
        blocks:  extract_blocks 的输出
        multi_column: 是否启用多栏排序(MVP 默认 False,即按 y 升序)
    """
    if not blocks:
        return []

    def y_of(b: dict[str, Any]) -> float:
        bbox = b.get("bbox")
        if not bbox:
            return 0.0
        return float(bbox.get("y0", 0.0))

    def x_of(b: dict[str, Any]) -> float:
        bbox = b.get("bbox")
        if not bbox:
            return 0.0
        return float(bbox.get("x0", 0.0))

    if not multi_column:
        return sorted(blocks, key=y_of)

    # 多栏占位实现:简单按 x 分两栏后再按 y 排
    # M2 替换为基于版面分析的实现
    sorted_blocks = sorted(blocks, key=lambda b: (x_of(b) > _median_x(blocks), y_of(b)))
    return sorted_blocks


def _median_x(blocks: list[dict[str, Any]]) -> float:
    xs = []
    for b in blocks:
        bbox = b.get("bbox")
        if bbox:
            xs.append(float(bbox.get("x0", 0.0)))
    if not xs:
        return 0.0
    xs.sort()
    return xs[len(xs) // 2]
