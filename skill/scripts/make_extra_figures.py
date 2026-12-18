"""추가 분석에 쓸 그림을 만든다.

세 장을 그린다.

그림 4  각 단계 반응 자리의 3차원 공간 채움(CPK) 그림. 반응 자리를 고리로 표시한다.
그림 5  단계별 반응 엔탈피. PM7 값만 쓴 것과 실험값으로 보정한 것을 나란히 둔다.
그림 6  반응 자리의 묻힌 부피 비율.

CPK 그림은 외부 분자 뷰어 없이 직접 그린다. PM7 로 최적화한 좌표를 주성분 분석으로
돌려 가장 넓게 퍼지는 면이 화면과 나란해지도록 놓고, 깊이 순으로 공을 겹쳐 그린다.
공 색과 반지름은 CPK 관례와 Bondi 반데르발스 반지름을 따른다.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_figures import font, wrap, centered_lines, block_height  # noqa: E402

from rdkit import Chem, RDLogger  # noqa: E402

RDLogger.DisableLog("rdApp.*")

NAVY = (23, 42, 71)
TEAL = (0, 110, 120)
GRAY = (90, 98, 110)
RED = (190, 40, 40)
BLUE = (40, 80, 180)
GOLD = (210, 150, 20)
WHITE = (255, 255, 255)

# CPK 색과 Bondi 반데르발스 반지름 (Å).
CPK = {
    "H": ((236, 236, 236), 1.20),
    "C": ((100, 100, 100), 1.70),
    "N": ((48, 80, 248), 1.55),
    "O": ((220, 40, 30), 1.52),
    "F": ((144, 224, 80), 1.47),
    "S": ((230, 200, 50), 1.80),
}


def orient(coords: np.ndarray) -> np.ndarray:
    """가장 넓게 퍼지는 두 방향이 화면의 가로세로가 되도록 좌표를 돌린다."""
    centred = coords - coords.mean(axis=0)
    # 공분산의 고유벡터가 퍼짐이 큰 방향이다. 큰 쪽부터 가로, 세로, 깊이로 쓴다.
    _, _, axes = np.linalg.svd(centred, full_matrices=False)
    return centred @ axes.T


def shade(colour, factor: float):
    return tuple(max(0, min(255, int(c * factor))) for c in colour)


def draw_cpk(draw, mol, centre_indices, box, label_font):
    """공간 채움 그림 한 장을 box = (x0, y0, x1, y1) 안에 그린다."""
    conf = mol.GetConformer()
    raw = np.array(
        [list(conf.GetAtomPosition(i)) for i in range(mol.GetNumAtoms())], dtype=float
    )
    coords = orient(raw)
    radii = np.array([CPK.get(a.GetSymbol(), ((200, 200, 200), 1.7))[1] for a in mol.GetAtoms()])

    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    span_x = (coords[:, 0] + radii).max() - (coords[:, 0] - radii).min()
    span_y = (coords[:, 1] + radii).max() - (coords[:, 1] - radii).min()
    scale = min(width / span_x, height / span_y) * 0.94
    mid_x = ((coords[:, 0] + radii).max() + (coords[:, 0] - radii).min()) / 2
    mid_y = ((coords[:, 1] + radii).max() + (coords[:, 1] - radii).min()) / 2
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def to_screen(point):
        return (
            cx + (point[0] - mid_x) * scale,
            cy - (point[1] - mid_y) * scale,
        )

    # 먼 원자부터 그려야 가까운 원자가 위에 덮인다.
    order = np.argsort(coords[:, 2])
    for index in order:
        atom = mol.GetAtomWithIdx(int(index))
        colour, radius = CPK.get(atom.GetSymbol(), ((200, 200, 200), 1.7))
        sx, sy = to_screen(coords[index])
        r = radius * scale
        # 가장자리를 어둡게, 왼쪽 위를 밝게 해서 공처럼 보이게 한다.
        steps = 14
        for s in range(steps):
            t = s / (steps - 1)
            rr = r * (1.0 - 0.72 * t)
            factor = 0.55 + 0.75 * t
            ox, oy = -r * 0.30 * t, -r * 0.30 * t
            draw.ellipse(
                [sx + ox - rr, sy + oy - rr, sx + ox + rr, sy + oy + rr],
                fill=shade(colour, factor),
            )
        draw.ellipse([sx - r, sy - r, sx + r, sy + r], outline=shade(colour, 0.35), width=2)

    # 반응 자리는 맨 위에 고리로 표시한다.
    rings = []
    for index in centre_indices:
        sx, sy = to_screen(coords[index])
        r = radii[index] * scale
        for pad, colour in ((6, WHITE), (3, GOLD)):
            draw.ellipse(
                [sx - r - pad, sy - r - pad, sx + r + pad, sy + r + pad],
                outline=colour,
                width=4,
            )
        rings.append((sx, sy, r + 9))

    # 반응 자리가 둘이면 화면에서 거의 겹쳐 보일 수 있다. 그럴 때 이름표를 공 옆에
    # 붙이면 고리를 가리므로, 자리가 둘 이상이면 이름표를 왼쪽 위에 모으고 지시선을
    # 긋는다. 하나뿐이면 공 위에 바로 붙인다.
    stack = len(rings) > 1
    for number, (sx, sy, r) in enumerate(rings, start=1):
        tag = "반응 자리" if len(rings) == 1 else f"반응 자리 {number}"
        tw = draw.textlength(tag, font=label_font)
        if stack:
            bx = box[0] + 14
            by = box[1] + 14 + (number - 1) * 40
            anchor = (bx + tw + 16, by + 15)
        else:
            bx, by = sx - tw / 2 - 8, sy - r - 34
            anchor = (sx, by + 30)
        angle = math.atan2(sy - anchor[1], sx - anchor[0])
        draw.line(
            [anchor[0], anchor[1], sx - r * math.cos(angle), sy - r * math.sin(angle)],
            fill=GOLD,
            width=3,
        )
        draw.rectangle([bx, by, bx + tw + 16, by + 30], fill=WHITE, outline=GOLD, width=2)
        draw.text((bx + 8, by + 4), tag, font=label_font, fill=NAVY)


def fig_cpk(results_dir: Path, sterics, out: Path) -> None:
    sites = [s for s in sterics["sites"] if s["role"] == "친전자체"]
    f_title, f_small, f_tag, f_head = font(26, True), font(20), font(19), font(34, True)

    cell_w, cell_h = 560, 500
    cols = 2
    rows = math.ceil(len(sites) / cols)
    pad = 36
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    caption_heights = []
    for site in sites:
        text = f"{site['forward_step']}단계 · {site['species_name']}"
        caption_heights.append(block_height(probe, text, f_title, cell_w - 20))
    note_h = max(caption_heights) + 8

    detail_heights = []
    for site in sites:
        text = (
            f"묻힌 부피 {site['buried_volume_percent']}% · "
            f"용매 접근 넓이 {site['atom_sasa_square_angstrom']} Å² · "
            f"4 Å 안 무거운 원자 {site['heavy_atoms_within_4_angstrom']}개"
        )
        detail_heights.append(block_height(probe, text, f_small, cell_w - 20))
    detail_h = max(detail_heights) + 6

    head_h = 70
    img_h = cell_h
    total_w = pad * 2 + cols * cell_w + (cols - 1) * pad
    total_h = pad * 2 + head_h + rows * (note_h + img_h + detail_h + pad)
    canvas = Image.new("RGB", (total_w, total_h), WHITE)
    d = ImageDraw.Draw(canvas)

    d.text((pad, pad), "반응 자리의 3차원 공간 채움 구조", font=f_head, fill=NAVY)
    d.text(
        (pad, pad + 44),
        "PM7 로 최적화한 구조이다. 금색 고리가 시약이 공격하는 원자이다.",
        font=f_small,
        fill=GRAY,
    )

    for index, site in enumerate(sites):
        row, col = divmod(index, cols)
        cx0 = pad + col * (cell_w + pad)
        cy0 = pad + head_h + row * (note_h + img_h + detail_h + pad)

        title = f"{site['forward_step']}단계 · {site['species_name']}"
        centered_lines(d, cx0 + cell_w / 2, cy0, title, f_title, NAVY, cell_w - 20)

        mol = Chem.MolFromMolFile(str(results_dir / site["structure_file"]), removeHs=False)
        box = (cx0, cy0 + note_h, cx0 + cell_w, cy0 + note_h + img_h)
        d.rectangle(list(box), outline=(225, 228, 233), width=2)
        centres = [m["atom_index"] for m in site["per_match"]]
        draw_cpk(d, mol, centres, box, f_tag)

        detail = (
            f"묻힌 부피 {site['buried_volume_percent']}% · "
            f"용매 접근 넓이 {site['atom_sasa_square_angstrom']} Å² · "
            f"4 Å 안 무거운 원자 {site['heavy_atoms_within_4_angstrom']}개"
        )
        centered_lines(
            d, cx0 + cell_w / 2, cy0 + note_h + img_h + 6, detail, f_small, GRAY, cell_w - 20
        )

    canvas.save(out)
    print(f"  {out}")


def fig_enthalpy(mopac, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for candidate in (r"C:\Windows\Fonts\malgun.ttf",):
        if Path(candidate).exists():
            font_manager.fontManager.addfont(candidate)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=candidate).get_name()
            break
    plt.rcParams["axes.unicode_minus"] = False

    steps = [s for s in mopac["steps"] if s["balanced"]]
    labels = [f"{s['forward_step']}단계" for s in steps]
    raw = [s["reaction_enthalpy_kcal_per_mol"] for s in steps]
    anchored = [s["anchored_reaction_enthalpy_kcal_per_mol"] for s in steps]

    x = np.arange(len(steps))
    fig, ax = plt.subplots(figsize=(9.5, 5.0), dpi=160)
    b1 = ax.bar(x - 0.2, raw, 0.4, label="PM7 값만 사용", color="#b8c4d4", edgecolor="#5a6270")
    b2 = ax.bar(x + 0.2, anchored, 0.4, label="작은 분자를 실험값으로 교체",
                color="#1f6f78", edgecolor="#13454a")

    for bars in (b1, b2):
        for bar in bars:
            height = bar.get_height()
            ax.annotate(
                f"{height:+.1f}",
                (bar.get_x() + bar.get_width() / 2, height),
                textcoords="offset points",
                xytext=(0, 6 if height >= 0 else -16),
                ha="center",
                fontsize=10,
            )

    ax.axhline(0, color="#30363d", linewidth=1.2)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("반응 엔탈피 (kcal/mol)")
    ax.set_title("단계별 반응 엔탈피 — 기체 상태, 298 K")
    lo, hi = min(raw + anchored), max(raw + anchored)
    ax.set_ylim(lo - 14, hi + 14)
    ax.legend(loc="lower left", fontsize=10)
    ax.grid(axis="y", alpha=0.3)
    ax.text(
        0.99,
        0.02,
        "음수가 발열이다.",
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        fontsize=9,
        color="#5a6270",
    )
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"  {out}")


def fig_buried(sterics, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for candidate in (r"C:\Windows\Fonts\malgun.ttf",):
        if Path(candidate).exists():
            font_manager.fontManager.addfont(candidate)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=candidate).get_name()
            break
    plt.rcParams["axes.unicode_minus"] = False

    sites = sterics["sites"]
    labels = [f"{s['forward_step']}단계\n{s['role']}" for s in sites]
    values = [s["buried_volume_percent"] for s in sites]
    colours = ["#1f6f78" if s["role"] == "친전자체" else "#c08a2e" for s in sites]

    fig, ax = plt.subplots(figsize=(9.5, 5.0), dpi=160)
    bars = ax.bar(range(len(sites)), values, 0.56, color=colours, edgecolor="#13454a")
    for bar, value in zip(bars, values):
        ax.annotate(
            f"{value:.1f}%",
            (bar.get_x() + bar.get_width() / 2, value),
            textcoords="offset points",
            xytext=(0, 6),
            ha="center",
            fontsize=11,
        )
    ax.set_xticks(range(len(sites)))
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylabel("묻힌 부피 비율 (%)")
    ax.set_ylim(0, 78)
    ax.set_title("반응 자리 둘레 3.5 Å 안이 얼마나 차 있는가")
    ax.grid(axis="y", alpha=0.3)
    from matplotlib.patches import Patch

    ax.legend(
        handles=[
            Patch(facecolor="#1f6f78", edgecolor="#13454a", label="공격을 받는 자리(친전자체)"),
            Patch(facecolor="#c08a2e", edgecolor="#13454a", label="공격하는 자리(친핵체)"),
        ],
        loc="lower right",
        fontsize=10,
    )
    ax.text(
        0.99,
        0.97,
        "값이 클수록 시약이 닿기 어렵다.",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=9,
        color="#5a6270",
    )
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"  {out}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()

    raw = args.results_dir / "raw"
    mopac = json.loads((raw / "mopac_results.json").read_text(encoding="utf-8"))
    sterics = json.loads((raw / "sterics_results.json").read_text(encoding="utf-8"))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    print("추가 분석 그림을 만든다.")
    fig_cpk(args.results_dir, sterics, args.out_dir / "fig4_cpk.png")
    fig_enthalpy(mopac, args.out_dir / "fig5_enthalpy.png")
    fig_buried(sterics, args.out_dir / "fig6_buried.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
