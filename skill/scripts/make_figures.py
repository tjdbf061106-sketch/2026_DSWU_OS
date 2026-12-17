#!/usr/bin/env python
"""summary.json 으로 보고서 그림 3개를 만든다.

이 파일은 교수님 예시의 skill/synthesis-report/scripts/make_figures.py 를 가져와
글자 배치만 고친 것이다. 원본의 wrap() 은 공백 기준으로만 줄을 나누기 때문에
공백이 없는 한국어 IUPAC 이름이 칸을 넘쳐 겹쳤다. split_long() 을 더해 붙임표와
닫는 괄호 뒤에서 자르게 했고, 설명 글 높이를 미리 재서 단계별 칸 높이를
결정하도록 바꿨다. 그림의 구성과 색은 원본 그대로다. RDKit, Pillow, matplotlib 이 필요하다(수업 conda 환경에 있다).

  fig1_route.png        정방향 합성 경로: 단계마다 출발물질 → 생성물 구조와 이름, 재고 표기
  fig2_conditions.png   단계별 1위 조건 후보(ASKCOS, Parrot)의 성분 구조
  fig3_yieldbert.png    Yield-BERT의 학습 범위 안 대조 3건: 실측 대 예측 수율

사용: python make_figures.py --dir results/propranolol --out report/figures
"""
import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont
from rdkit import Chem
from rdkit.Chem import Draw

FONT_CANDIDATES = [r"C:\Windows\Fonts\malgun.ttf", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
                   "/System/Library/Fonts/AppleSDGothicNeo.ttc"]
FONT_BOLD_CANDIDATES = [r"C:\Windows\Fonts\malgunbd.ttf", "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"]
TEAL, NAVY, GRAY, PURPLE, RED = "#006D70", "#162B48", "#47596B", "#644D99", "#B3261E"


def font(size, bold=False):
    for path in (FONT_BOLD_CANDIDATES if bold else []) + FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    raise SystemExit("한글 글꼴을 찾지 못했다. FONT_CANDIDATES 에 글꼴 경로를 추가한다.")


def mol_image(smiles, size):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise SystemExit("SMILES를 읽지 못했다: %s" % smiles)
    return Draw.MolToImage(mol, size=size).convert("RGB")


BREAK_AFTER = "-)]},·"


def split_long(draw, word, fnt, max_w):
    """공백 없는 긴 낱말을 칸 안에 들어가는 조각으로 자른다.

    한국어 IUPAC 이름에는 공백이 없어서 공백 기준 줄바꿈이 통하지 않는다.
    가능하면 붙임표나 닫는 괄호 뒤에서 자르고, 그런 자리가 없으면 글자 단위로
    자른다.
    """
    pieces, cur = [], ""
    for ch in word:
        if cur and draw.textlength(cur + ch, font=fnt) > max_w:
            cut = next((i for i in range(len(cur) - 1, 0, -1) if cur[i - 1] in BREAK_AFTER), 0)
            if cut and draw.textlength(cur[:cut], font=fnt) <= max_w:
                pieces.append(cur[:cut])
                cur = cur[cut:] + ch
            else:
                pieces.append(cur)
                cur = ch
        else:
            cur += ch
    if cur:
        pieces.append(cur)
    return pieces


def wrap(draw, text, fnt, max_w):
    """칸 너비에 맞춰 줄을 나눈다. 공백이 없는 긴 낱말도 잘라서 넘치지 않게 한다."""
    lines, cur = [], ""
    for word in (text or "").split(" "):
        parts = split_long(draw, word, fnt, max_w) if draw.textlength(word, font=fnt) > max_w else [word]
        for part in parts:
            trial = (cur + " " + part).strip()
            if cur and draw.textlength(trial, font=fnt) > max_w:
                lines.append(cur)
                cur = part
            else:
                cur = trial
    if cur:
        lines.append(cur)
    return lines or [""]


def block_height(draw, text, fnt, max_w, gap=4):
    """wrap 한 결과가 차지하는 세로 길이."""
    return len(wrap(draw, text, fnt, max_w)) * (fnt.size + gap)


def centered_lines(draw, cx, y, text, fnt, fill, max_w, gap=4):
    """가운데 정렬로 여러 줄을 쓰고 다음 y 를 돌려준다."""
    for line in wrap(draw, text, fnt, max_w):
        draw.text((cx - draw.textlength(line, font=fnt) / 2, y), line, font=fnt, fill=fill)
        y += fnt.size + gap
    return y


def arrow(draw, x0, x1, y, color=NAVY):
    draw.line([(x0, y), (x1, y)], fill=color, width=4)
    draw.polygon([(x1, y), (x1 - 16, y - 9), (x1 - 16, y + 9)], fill=color)


# ---------------------------------------------------------------------------------------------
def fig_route(summary, out):
    steps = summary["route"]["steps"]
    f_name, f_small, f_head, f_big = font(28), font(22), font(28, True), font(40, True)
    cw, ch, plus_w, arrow_w, pad = 340, 230, 60, 140, 20
    head_h = 50
    width = 2 * pad + 3 * cw + plus_w + arrow_w

    # 설명 글의 높이는 이름 길이에 따라 달라지므로 먼저 재고 그 값으로 칸을 잡는다.
    # 고정 높이로 두면 긴 IUPAC 이름이 다음 단계 그림을 침범한다.
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8), "white"))
    cap_heights = []
    for st in steps:
        blocks = [(c["name_ko"] or c["smiles"], c["stock"]) for c in st["reactants"]]
        prod = st["products"][0]
        blocks.append((prod["name_ko"] or prod["smiles"], st["reaction_class_ko"]))
        cap_heights.append(max(
            block_height(probe, name, f_name, cw - 10)
            + block_height(probe, sub, f_small, cw - 10, gap=2)
            for name, sub in blocks
        ) + 30)
    row_heights = [head_h + ch + cap for cap in cap_heights]

    img = Image.new("RGB", (width, sum(row_heights) + 2 * pad), "white")
    d = ImageDraw.Draw(img)
    y0 = pad
    for st, row_h in zip(steps, row_heights):
        d.text((pad, y0), "%d단계" % st["forward_step"], font=f_head, fill=TEAL)
        d.text((pad + 110, y0 + 4), "AiZynthFinder 정책 확률 %.4f" % st["policy_probability"], font=f_small, fill=GRAY)
        ym = y0 + head_h
        x = pad
        for j, comp in enumerate(st["reactants"]):
            img.paste(mol_image(comp["smiles"], (cw, ch)), (x, ym))
            y = centered_lines(d, x + cw / 2, ym + ch + 2, comp["name_ko"] or comp["smiles"], f_name, NAVY, cw - 10)
            centered_lines(d, x + cw / 2, y + 2, comp["stock"], f_small, GRAY, cw - 10, gap=2)
            x += cw
            if j < len(st["reactants"]) - 1:
                d.text((x + plus_w / 2 - 12, ym + ch / 2 - 24), "+", font=f_big, fill=NAVY)
                x += plus_w
        arrow(d, x + 20, x + arrow_w - 15, ym + ch // 2)
        x += arrow_w
        prod = st["products"][0]
        img.paste(mol_image(prod["smiles"], (cw, ch)), (x, ym))
        y = centered_lines(d, x + cw / 2, ym + ch + 2, prod["name_ko"] or prod["smiles"], f_name, PURPLE, cw - 10)
        centered_lines(d, x + cw / 2, y + 2, st["reaction_class_ko"], f_small, GRAY, cw - 10, gap=2)
        y0 += row_h
    img.save(out / "fig1_route.png")


def fig_conditions(summary, out):
    steps = summary["route"]["steps"]
    f_name, f_small, f_head, f_group = font(22), font(20), font(28, True), font(26, True)
    cell_w, cell_h = 200, 140
    ask_cols, par_cols, gap, pad = 3, 2, 70, 20
    width = 2 * pad + (ask_cols + par_cols) * cell_w + gap
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8), "white"))

    # 단계 제목에는 긴 IUPAC 이름 두 개가 들어가므로 한 줄에 담기지 않는다.
    # 제목과 성분 이름의 높이를 먼저 재서 단계별 칸 높이를 정한다.
    plans = []
    for st in steps:
        c = summary["conditions"][st["id"]]
        a, p_ = c["askcos"][0], c["parrot"][0]
        names = " + ".join(r["name_ko"] for r in st["reactants"]) + " → " + st["products"][0]["name_ko"]
        title = "%d단계  %s" % (st["forward_step"], names)
        groups = [
            (pad, "ASKCOS 1위", [(x["smiles"], x["name_ko"], "") for x in a["components"]],
             ["%.2f K (%.2f °C)" % (a["temperature_K"], a["temperature_C"]), "점수 %.5f" % a["score"]],
             a["review_flags"]),
            (pad + ask_cols * cell_w + gap, "Parrot 1위",
             [(v["smiles"], v["name_ko"], k) for k, v in p_["slots"].items()],
             ["온도 예측 없음", "점수 %g" % p_["score"]], []),
        ]
        label_h = max(
            block_height(probe, name, f_name, cell_w - 8, gap=2)
            + block_height(probe, slot, f_small, cell_w - 8, gap=2)
            for _, _, comps, _, _ in groups for _, name, slot in comps
        )
        title_h = block_height(probe, title, f_head, width - 2 * pad) + 12
        flag_h = max(
            (block_height(probe, " ".join(flags), f_small, ask_cols * cell_w - 8, gap=2) if flags else 0)
            for *_, flags in groups
        )
        body_h = f_group.size + 18 + cell_h + 8 + label_h + 2 * 26 + flag_h + 24
        plans.append((title, title_h, groups, label_h, body_h))

    img = Image.new("RGB", (width, pad + sum(t + b for _, t, _, _, b in plans)), "white")
    d = ImageDraw.Draw(img)
    y0 = pad
    for title, title_h, groups, label_h, body_h in plans:
        y = y0
        for line in wrap(d, title, f_head, width - 2 * pad):
            d.text((pad, y), line, font=f_head, fill=TEAL)
            y += f_head.size + 4
        y = y0 + title_h
        for gx, gtitle, comps, notes, flags in groups:
            d.text((gx, y), gtitle, font=f_group, fill=NAVY)
            top = y + f_group.size + 18
            for k, (smi, name, slot) in enumerate(comps):
                x = gx + k * cell_w
                img.paste(mol_image(smi, (cell_w, cell_h)), (x, top))
                ny = centered_lines(d, x + cell_w / 2, top + cell_h + 2, name, f_name, NAVY, cell_w - 8, gap=2)
                if slot:
                    centered_lines(d, x + cell_w / 2, ny, slot, f_small, GRAY, cell_w - 8, gap=2)
            ny = top + cell_h + 8 + label_h + 10
            for line in notes:
                d.text((gx, ny), line, font=f_small, fill=GRAY)
                ny += 26
            if flags:
                for line in wrap(d, "검토 필요: " + " ".join(flags), f_small, ask_cols * cell_w - 8):
                    d.text((gx, ny), line, font=f_small, fill=RED)
                    ny += f_small.size + 2
        y0 += title_h + body_h
    img.save(out / "fig2_conditions.png")


def fig_yieldbert(summary, out):
    plt.rcParams["font.family"] = "Malgun Gothic"
    plt.rcParams["axes.unicode_minus"] = False
    ctr = summary["yields"]["checks"]["yieldbert"]["in_domain_controls"]
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=200)
    xs = range(len(ctr))
    ax.bar([x - 0.19 for x in xs], [c["true_percent"] for c in ctr], 0.36, color="#9BB0C1", label="실측 수율")
    ax.bar([x + 0.19 for x in xs], [c["predicted_percent"] for c in ctr], 0.36, color=TEAL, label="Yield-BERT 예측")
    for x, c in zip(xs, ctr):
        ax.text(x - 0.19, c["true_percent"] + 1.5, "%.2f" % c["true_percent"], ha="center", fontsize=9, color=NAVY)
        ax.text(x + 0.19, c["predicted_percent"] + 1.5, "%.2f" % c["predicted_percent"], ha="center", fontsize=9, color=NAVY)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(["조합 %s\n절대 오차 %.2f %%p" % (c["label"], c["abs_error_pp"]) for c in ctr])
    for tick, c in zip(ax.get_xticklabels(), ctr):
        tick.set_color(RED if c["abs_error_pp"] > 20 else NAVY)
    # 대조군은 실측 수율의 최저/중앙/최고를 고르므로 마지막 막대가 100 % 에 닿는다.
    # 위쪽 여유를 두지 않으면 값 라벨이 잘리고 범례가 막대와 겹친다.
    ax.set_ylim(0, 118)
    ax.set_ylabel("수율 (%)")
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "fig3_yieldbert.png")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    summary = json.loads((args.dir / "summary.json").read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    fig_route(summary, args.out)
    fig_conditions(summary, args.out)
    fig_yieldbert(summary, args.out)
    print("그림 3개 저장:", args.out)


if __name__ == "__main__":
    main()
