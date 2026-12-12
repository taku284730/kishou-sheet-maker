#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
気象通報教材 - 記入用シートメーカー v2.7.4-domestic-furigana

v0.3
-----
・観測記号の描画を jpweatherplot ライブラリへ移行
・チェックした地点   : 生徒が書き込む地点（空の観測点○）
・チェックしていない地点:
    jpweatherplot で天気記号・風向風力・気圧・気温を印刷
・左の聞き取りメモ欄には「生徒が書く地点」だけを表示
・A4横PDF保存
・Cartopy の地図上へ jpweatherplot.add_station_model_geo() で直接配置
・将来 MetPy の参考等圧線を同じ地図へ重ねられる構造

現在は2026年8月10日12時の気象通報データを固定収録。
"""

from __future__ import annotations

from dataclasses import dataclass

import warnings
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import numpy as np
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import cartopy.crs as ccrs
import cartopy.feature as cfeature

try:
    from jpweatherplot import (
        add_station_model_geo,
        add_blank_station_circle,
        add_isobar_hint_point,
        Observation,
        get_station,
        list_stations,
        load_tsuhou,
        load_tsuhou_url,
        load_tsuhou_text_url,
        parse_tsuhou_text,
        parse_isobar_hints,
        list_tsuhou_available,
    )
    JPWEATHERPLOT_AVAILABLE = True
    JPWEATHERPLOT_IMPORT_ERROR = None
except Exception as exc:
    add_station_model_geo = None
    add_blank_station_circle = None
    add_isobar_hint_point = None
    Observation = None
    get_station = None
    list_stations = None
    load_tsuhou = None
    load_tsuhou_url = None
    load_tsuhou_text_url = None
    parse_tsuhou_text = None
    parse_isobar_hints = None
    list_tsuhou_available = None
    JPWEATHERPLOT_AVAILABLE = False
    JPWEATHERPLOT_IMPORT_ERROR = exc

try:
    import metpy  # 将来の参考等圧線用
    METPY_AVAILABLE = True
except Exception:
    METPY_AVAILABLE = False


# ============================================================
# 1. データ
# ============================================================

RECOMMENDED_20 = {
    "石垣島","那覇","名瀬",
    "鹿児島","福江",
    "足摺岬","室戸岬",
    "浜田","西郷",
    "大阪","潮岬",
    "御前崎","銚子",
    "輪島","相川",
    "仙台","宮古","秋田",
    "函館","根室",
}

DATE_TEXT_DEFAULT = ""


FOREIGN_REGIONS = {
    "ロシア極東",
    "朝鮮半島",
    "台湾",
    "中国",
    "フィリピン",
    "太平洋島しょ",
}


def is_foreign_observation(obs):
    return obs.station.region in FOREIGN_REGIONS



# ============================================================
# 2. 表示設定
# ============================================================

# 広域天気図用の投影法
# 気象通報の個人練習用天気図に近い見え方を狙う。
MAP_CRS = ccrs.LambertConformal(
    central_longitude=140.0,
    central_latitude=35.0,
    standard_parallels=(20.0, 50.0),
)

# 観測地点など、緯度・経度で与えるデータ用
DATA_CRS = ccrs.PlateCarree()

A4_LANDSCAPE_INCH = (11.69, 8.27)

# 参考用紙の地図枠に近づけるため、
# 緯度経度の「対角2点」ではなく、
# 横幅と縦幅を別々の基準点から決める。
#
# 上辺はおおむね 94E～170E、
# 縦方向はおおむね 14N～52N を見込む。
_WIDE_LEFT = MAP_CRS.transform_point(94.0, 35.0, DATA_CRS)
_WIDE_RIGHT = MAP_CRS.transform_point(170.0, 35.0, DATA_CRS)
_WIDE_BOTTOM = MAP_CRS.transform_point(140.0, 14.0, DATA_CRS)
_WIDE_TOP = MAP_CRS.transform_point(140.0, 52.0, DATA_CRS)

MAP_XLIM = (_WIDE_LEFT[0], _WIDE_RIGHT[0])
MAP_YLIM = (_WIDE_BOTTOM[1], _WIDE_TOP[1])

# 観測点記号の共通サイズ。
# 空欄地点も印刷済み地点も「同じ円」を使う。
# 半径8 pt → 直径16 pt（印刷時 約5.6 mm）。
STATION_SYMBOL_RADIUS_PT = 3.2
STATION_SYMBOL_LINE_WIDTH = 0.72

# 記号全体も円サイズに合わせて少し大きめにする。
STATION_SHAFT_LENGTH_PT = 10.0
STATION_FEATHER_LENGTH_PT = 2.2
STATION_FIRST_FEATHER_LENGTH_PT = 3.2
STATION_FEATHER_SPACING_PT = 1.4
STATION_VALUE_FONTSIZE = 4.4
STATION_MODIFIER_FONTSIZE = 4.8



# ============================================================
# 地図の下地に常時表示する地域名・海域名
# ============================================================
#
# 気象通報の個人練習用天気図を参考にした教材用ラベル。
# 経緯度は「文字を置くための概略位置」であり、
# 観測地点のような精密座標ではない。
MAP_GEOGRAPHIC_LABELS = [
    # 大地域
    ("シベリア", 119.0, 48.0, 5.5, 0),
    ("中国東北区", 122.0, 42.0, 5.0, -8),

    # 河川流域
    ("アムール川上流", 120.0, 45.2, 4.4, 0),
    ("アムール川中流", 130.0, 45.0, 4.4, 0),
    ("アムール川下流", 138.5, 47.0, 4.4, 0),

    ("黄河上流", 104.0, 37.0, 4.4, -8),
    ("黄河中流", 111.0, 37.3, 4.4, -12),
    ("黄河下流", 117.5, 36.7, 4.4, -14),

    ("長江上流", 106.0, 29.3, 4.4, -8),
    ("長江中流", 113.0, 29.8, 4.4, -10),
    ("長江下流", 119.0, 30.5, 4.4, -12),

    # 海域
    ("オホーツク海", 151.0, 49.0, 5.0, 0),
    ("日本海", 135.0, 39.0, 5.0, 0),
    ("東シナ海", 125.0, 27.5, 5.0, -10),
    ("南シナ海", 114.0, 18.5, 5.0, -8),
    ("太平洋", 151.0, 27.0, 5.0, 0),

    # 日本周辺
    ("千島列島", 151.2, 44.0, 4.4, 58),
    ("日本の東", 153.5, 36.0, 4.7, -18),
    ("四国の南", 136.0, 28.5, 4.7, 0),
    ("沖縄の南", 128.0, 20.5, 4.7, -10),
    ("小笠原諸島", 142.8, 22.0, 4.4, 90),
    ("マリアナ諸島", 148.5, 17.5, 4.7, 0),
    ("フィリピンの東", 132.0, 18.5, 4.7, 0),

    # 海峡
    ("台湾海峡", 119.4, 23.4, 4.2, 62),
    ("バシー海峡", 121.5, 20.0, 4.2, -12),
    ("ルソン海峡", 121.5, 19.0, 4.2, -12),
]


def draw_geographic_labels(ax):
    """個人練習用天気図のような地域名・海域名を下地として描く。"""
    for label, lon, lat, fontsize, rotation in MAP_GEOGRAPHIC_LABELS:
        ax.text(
            lon,
            lat,
            label,
            transform=DATA_CRS,
            fontsize=fontsize,
            color="0.43",
            alpha=0.92,
            ha="center",
            va="center",
            rotation=rotation,
            rotation_mode="anchor",
            zorder=3,
        )


def setup_japanese_font():
    candidates = [
        "Hiragino Sans","Hiragino Kaku Gothic ProN",
        "Yu Gothic","YuGothic","Meiryo",
        "Noto Sans CJK JP","Noto Sans JP",
        "IPAexGothic",
    ]
    installed = {f.name for f in font_manager.fontManager.ttflist}
    for name in candidates:
        if name in installed:
            plt.rcParams["font.family"] = name
            return name
    warnings.warn("日本語フォントが見つかりません。")
    return "DejaVu Sans"


# ============================================================
# 3. 観測記号（jpweatherplot）
# ============================================================

def ensure_jpweatherplot():
    """jpweatherplot が使えるか確認する。"""
    if not JPWEATHERPLOT_AVAILABLE:
        raise RuntimeError(
            "jpweatherplot が見つかりません。\n\n"
            "GitHub版をインストールしてから実行してください。\n"
            "例:\n"
            "git clone https://github.com/taku284730/jpweatherplot.git\n"
            "cd jpweatherplot\n"
            "pip install ."
        )


def draw_station_name(ax, obs):
    """観測地点名を常に小さく表示する。"""
    ax.annotate(
        obs.name,
        xy=(obs.lon, obs.lat),
        xycoords=DATA_CRS._as_mpl_transform(ax),
        xytext=(3.5, -3.5),
        textcoords="offset points",
        fontsize=4.0,
        color="0.25",
        ha="left",
        va="top",
        zorder=10,
    )


def draw_base_station(ax, station):
    """
    気象通報の全登録地点に、あらかじめ空の観測点○と地点名を描く。

    これは観測値の有無やチェック状態とは独立した「地図の下地」。
    したがって、入電なし・欠測・生徒記入地点でも必ず○と地点名が残る。
    """
    ensure_jpweatherplot()

    x, y = ax.projection.transform_point(
        station.lon,
        station.lat,
        DATA_CRS,
    )

    add_blank_station_circle(
        ax,
        x,
        y,
        radius=STATION_SYMBOL_RADIUS_PT,
        line_width=STATION_SYMBOL_LINE_WIDTH,
        zorder=7,
    )

    draw_station_name(ax, station)


def draw_prefilled_station(ax, obs):
    """未選択地点: jpweatherplot で観測記号一式を印刷する。"""
    ensure_jpweatherplot()

    # 風向・風力が欠測の地点は、観測点の円だけを表示する。
    # （気象通報側で「不明」のため、架空の風向記号は描かない）
    if obs.wind_direction is None or obs.wind_force is None:
        x, y = ax.projection.transform_point(
            obs.lon,
            obs.lat,
            DATA_CRS,
        )
        add_blank_station_circle(
            ax,
            x,
            y,
            radius=STATION_SYMBOL_RADIUS_PT,
            line_width=STATION_SYMBOL_LINE_WIDTH,
            zorder=9,
        )
        return

    add_station_model_geo(
        ax,
        obs.lon,
        obs.lat,
        weather=obs.weather,
        wind_direction=obs.wind_direction,
        wind_force=obs.wind_force,
        temperature=obs.temperature,
        pressure=obs.pressure,
        pressure_style="short",
        source_crs=DATA_CRS,

        # 空欄地点と同じ円サイズを使う。
        symbol_radius=STATION_SYMBOL_RADIUS_PT,
        weather_line_width=STATION_SYMBOL_LINE_WIDTH,
        wind_line_width=0.85,
        shaft_length=STATION_SHAFT_LENGTH_PT,
        feather_spacing=STATION_FEATHER_SPACING_PT,
        feather_length=STATION_FEATHER_LENGTH_PT,
        first_feather_length=STATION_FIRST_FEATHER_LENGTH_PT,
        modifier_fontsize=STATION_MODIFIER_FONTSIZE,
        value_fontsize=STATION_VALUE_FONTSIZE,
        temp_offset_pt=(-5.5, 4.8),
        pressure_offset_pt=(5.5, 4.8),
    )

def draw_blank_station(ax, obs):
    """
    選択地点はベースレイヤーの空○＋地点名をそのまま使う。
    追加描画は不要。
    """
    return None


# ============================================================
# 4. シート
# ============================================================


def draw_fuji_box(ax, observations, selected_names):
    """富士山はお手本にならい、地図右下の別枠に表示する。"""
    from matplotlib.patches import Rectangle

    x0, y0 = 0.885, 0.035
    w, h = 0.095, 0.105

    ax.add_patch(
        Rectangle(
            (x0, y0), w, h,
            transform=ax.transAxes,
            facecolor="white",
            edgecolor="black",
            linewidth=0.75,
            zorder=30,
        )
    )
    ax.text(
        x0 + w / 2, y0 + h - 0.022, "富士山",
        transform=ax.transAxes,
        ha="center", va="center",
        fontsize=5.0, zorder=31,
    )

    # 別枠中央の観測点○
    add_blank_station_circle(
        ax,
        x0 + w / 2,
        y0 + 0.040,
        radius=STATION_SYMBOL_RADIUS_PT,
        line_width=STATION_SYMBOL_LINE_WIDTH,
        xycoords=ax.transAxes,
        zorder=32,
    )

    # 富士山は気温のみ。選択されていないときだけ値を印刷。
    fuji_obs = next((o for o in observations if o.name == "富士山"), None)
    if (
        fuji_obs is not None
        and "富士山" not in selected_names
        and fuji_obs.temperature is not None
    ):
        ax.text(
            x0 + w / 2 + 0.018,
            y0 + 0.040,
            f"{int(round(fuji_obs.temperature))}",
            transform=ax.transAxes,
            ha="left", va="center",
            fontsize=STATION_VALUE_FONTSIZE,
            zorder=33,
        )


def _setup_overlay_axis(ax):
    """固定背景の上に重ねる透明な可変レイヤーを準備する。"""
    ax.set_xlim(*MAP_XLIM)
    ax.set_ylim(*MAP_YLIM)
    ax.patch.set_alpha(0.0)
    ax.set_frame_on(False)
    ax.set_xticks([])
    ax.set_yticks([])


def draw_map_background(ax):
    """
    毎回変わらない地図背景を描く。

    海岸線・国境・河川・緯経度線・地域名・全観測地点の空○・地点名は
    ここで一度だけ描き、GUIプレビューではキャッシュして使い回す。
    """
    ax.set_xlim(*MAP_XLIM)
    ax.set_ylim(*MAP_YLIM)

    ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="white", zorder=0)
    ax.add_feature(cfeature.OCEAN.with_scale("50m"), facecolor="white", zorder=0)
    ax.add_feature(
        cfeature.COASTLINE.with_scale("50m"),
        linewidth=0.7, edgecolor="0.20", zorder=2
    )
    ax.add_feature(
        cfeature.BORDERS.with_scale("50m"),
        linewidth=0.3, edgecolor="0.60", linestyle=":", zorder=2
    )
    ax.add_feature(
        cfeature.RIVERS.with_scale("50m"),
        linewidth=0.45,
        edgecolor="0.48",
        alpha=0.95,
        zorder=1.8,
    )

    gl = ax.gridlines(
        crs=DATA_CRS,
        draw_labels=True,
        x_inline=False,
        y_inline=False,
        linewidth=0.3,
        color="0.76",
        linestyle="-",
        alpha=0.9,
        xlocs=np.arange(94,172,2),
        ylocs=np.arange(14,54,2),
    )
    gl.top_labels = False
    gl.right_labels = False
    gl.xlabel_style = {"size": 5.2}
    gl.ylabel_style = {"size": 5.2}

    draw_geographic_labels(ax)

    # 全地点の空○＋地点名は固定背景。
    for station in list_stations():
        if station.name == "富士山":
            continue
        draw_base_station(ax, station)

    ax.set_title("天気図記入欄", fontsize=11, pad=7)


def draw_map_overlay(ax, observations, selected_names, isobar_hints=None):
    """
    選択内容や日付によって変わる部分だけを描く。

    固定背景は描き直さない。
    """
    _setup_overlay_axis(ax)

    for obs in observations:
        if obs.name == "富士山":
            continue
        if obs.name not in selected_names:
            draw_prefilled_station(ax, obs)

    # 漁業気象通報で伝えられる等圧線通過点を表示。
    # 観測地点の丸と区別しやすいよう、通過点は「＋」で示す。
    for hint in (isobar_hints or []):
        for lat, lon in hint.points:
            x, y = ax.projection.transform_point(
                lon,
                lat,
                DATA_CRS,
            )

            # PDF保存でも確実に残るよう、通常のMatplotlib artistで直接描画する。
            ax.plot(
                [x],
                [y],
                marker="+",
                markersize=4.8,
                markeredgewidth=0.75,
                color="black",
                linestyle="None",
                zorder=26,
            )

            # 気圧値は全地点に短縮表示（例: 1012 -> 12）。
            short_pressure = f"{int(round(hint.pressure)) % 100:02d}"
            ax.annotate(
                short_pressure,
                xy=(x, y),
                xytext=(3.0, 2.0),
                textcoords="offset points",
                fontsize=5.0,
                ha="left",
                va="bottom",
                color="black",
                zorder=27,
                annotation_clip=False,
            )

    draw_fuji_box(ax, observations, selected_names)


def draw_map(ax, observations, selected_names, isobar_hints=None):
    """
    PDF保存用。1枚のAxesに固定背景と可変レイヤーをまとめて描く。
    GUIプレビューでは draw_map_background / draw_map_overlay を別Axesで使う。
    """
    draw_map_background(ax)
    draw_map_overlay(
        ax,
        observations,
        selected_names,
        isobar_hints=isobar_hints,
    )



# 国内観測地点のふりがな（左側メモ欄専用）
# 「厳原」は気象庁表記に合わせて「いづはら」。
DOMESTIC_STATION_FURIGANA = {
    "石垣島": "いしがきじま",
    "那覇": "なは",
    "南大東島": "みなみだいとうじま",
    "名瀬": "なぜ",
    "鹿児島": "かごしま",
    "福江": "ふくえ",
    "厳原": "いづはら",
    "足摺岬": "あしずりみさき",
    "室戸岬": "むろとみさき",
    "松山": "まつやま",
    "浜田": "はまだ",
    "西郷": "さいごう",
    "大阪": "おおさか",
    "潮岬": "しおのみさき",
    "八丈島": "はちじょうじま",
    "大島": "おおしま",
    "御前崎": "おまえざき",
    "銚子": "ちょうし",
    "前橋": "まえばし",
    "小名浜": "おなはま",
    "輪島": "わじま",
    "相川": "あいかわ",
    "仙台": "せんだい",
    "宮古": "みやこ",
    "秋田": "あきた",
    "函館": "はこだて",
    "浦河": "うらかわ",
    "根室": "ねむろ",
    "稚内": "わっかない",
    "父島": "ちちじま",
    "南鳥島": "みなみとりしま",
    "富士山": "ふじさん",
}

def _draw_observation_memo_table(ax, observations, *, title, y_top, y_bottom):
    """指定した縦範囲に聞き取り用の表を描く。"""
    ax.text(
        .02, y_top + .012, title,
        fontsize=7.4, weight="bold", va="bottom"
    )

    cols = [
        ("地点", .02, .21),
        ("風向・風力", .21, .46),
        ("天気", .46, .61),
        ("気圧", .61, .78),
        ("気温", .78, .94),
    ]

    available_h = max(y_top - y_bottom, .05)
    row_h = min(.0315, available_h / max(len(observations) + 1, 1))
    table_bottom = y_top - row_h * (len(observations) + 1)

    ax.plot(
        [.02, .94, .94, .02, .02],
        [y_top, y_top, table_bottom, table_bottom, y_top],
        color=".25", lw=.7
    )

    for x in [.21, .46, .61, .78]:
        ax.plot([x, x], [y_top, table_bottom], color=".55", lw=.4)

    for i in range(len(observations) + 1):
        y = y_top - row_h * (i + 1)
        ax.plot([.02, .94], [y, y], color=".67", lw=.35)

    for label, x0, x1 in cols:
        ax.text(
            (x0 + x1) / 2,
            y_top - row_h / 2,
            label,
            fontsize=6.3,
            ha="center",
            va="center",
            weight="bold",
        )

    for i, obs in enumerate(observations):
        y = y_top - row_h * (i + 1.5)

        # ふりがなは「国内」メモ欄だけに表示する。
        reading = DOMESTIC_STATION_FURIGANA.get(obs.name) if title == "国内" else None

        if reading:
            # 1セル内で、ふりがなを地名の上に小さく配置する。
            # 行が詰まっている場合も隣の行にはみ出しにくい比率にする。
            ax.text(
                .03,
                y + row_h * .18,
                reading,
                fontsize=3.55,
                va="center",
                ha="left",
            )
            ax.text(
                .03,
                y - row_h * .17,
                obs.name,
                fontsize=5.75,
                va="center",
                ha="left",
            )
        else:
            ax.text(.03, y, obs.name, fontsize=6.2, va="center")

    return table_bottom


def draw_memo_table(ax, selected, date_text):
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    ax.text(.02, .975, "気象通報メモ欄", fontsize=12, weight="bold", va="top")
    ax.text(.02, .94, date_text, fontsize=9, va="top")
    ax.text(
        .02, .908,
        "チェックした地点だけを聞き取り、右の空欄地点へ記入する。",
        fontsize=7.0, va="top"
    )

    domestic = [o for o in selected if not is_foreign_observation(o)]
    foreign = [o for o in selected if is_foreign_observation(o)]

    table_top = .855

    if foreign:
        # 国内と国外の両方がある場合は、選択数に応じて縦幅を配分する。
        total = max(len(domestic) + len(foreign), 1)
        available = .58
        domestic_h = available * max(len(domestic), 1) / max(total, 2)
        domestic_h = min(max(domestic_h, .16), .40)
        foreign_h = available - domestic_h

        domestic_bottom = table_top - domestic_h
        _draw_observation_memo_table(
            ax, domestic,
            title="国内",
            y_top=table_top,
            y_bottom=domestic_bottom,
        )

        foreign_top = domestic_bottom - .045
        foreign_bottom = max(.285, foreign_top - foreign_h)
        last_bottom = _draw_observation_memo_table(
            ax, foreign,
            title="日本以外",
            y_top=foreign_top,
            y_bottom=foreign_bottom,
        )
    else:
        last_bottom = _draw_observation_memo_table(
            ax, domestic,
            title="国内",
            y_top=table_top,
            y_bottom=.30,
        )

    memo_top = max(last_bottom - .035, .245)
    ax.text(
        .02, memo_top,
        "高・低気圧、台風、前線、等圧線など",
        fontsize=7.3, weight="bold", va="top"
    )

    box_top = memo_top - .026
    box_bottom = .045
    if box_top > box_bottom:
        ax.plot(
            [.02, .94, .94, .02, .02],
            [box_top, box_top, box_bottom, box_bottom, box_top],
            color=".45", lw=.55
        )
        for frac in (.25, .5, .75):
            y = box_bottom + (box_top - box_bottom) * frac
            ax.plot(
                [.035, .925], [y, y],
                color=".82", lw=.35, linestyle="--"
            )


def make_sheet(observations, selected_names, date_text, isobar_hints=None):
    selected=[o for o in observations if o.name in selected_names]

    fig=plt.figure(figsize=A4_LANDSCAPE_INCH,dpi=120)
    gs=fig.add_gridspec(
        1,2,width_ratios=[0.24,0.76],
        left=.015,right=.992,top=.965,bottom=.025,wspace=.025
    )
    memo_ax=fig.add_subplot(gs[0,0])
    map_ax=fig.add_subplot(gs[0,1],projection=MAP_CRS)

    draw_memo_table(memo_ax,selected,date_text)
    draw_map(map_ax,observations,selected_names,isobar_hints=isobar_hints)

    fig.suptitle("気象通報 - 天気図作成シート",fontsize=12.5,y=.988)
    return fig


# ============================================================
# 5. GUI
# ============================================================

class App:
    def __init__(self,root):
        self.root=root
        root.title("気象通報 - 記入用シートメーカー v2.7.4-domestic-furigana")
        root.geometry("1560x920")

        setup_japanese_font()

        if not JPWEATHERPLOT_AVAILABLE:
            raise RuntimeError(
                "jpweatherplot の読み込みに失敗しました。\n"
                f"原因: {JPWEATHERPLOT_IMPORT_ERROR}"
            )

        self.report_options = list_tsuhou_available()
        if not self.report_options:
            raise RuntimeError("気象庁の気象通報データ一覧を取得できませんでした。")

        # 新しい日付を先頭に並べる
        self.report_options = list(reversed(self.report_options))
        self.report_map = {label: url for label, url in self.report_options}

        first_label, first_url = self.report_options[0]

        # 初回も原稿は1回だけ取得し、観測データと等圧線ヒントに分ける
        initial_text = load_tsuhou_text_url(first_url)
        self.observations = parse_tsuhou_text(initial_text)
        self.isobar_hints = parse_isobar_hints(initial_text)

        self.report_var = tk.StringVar(value=first_label)
        self.date_var = tk.StringVar(value=first_label)

        # 等圧線ヒント（＋と短縮気圧値）の表示切替
        self.show_isobar_hints_var = tk.BooleanVar(value=False)

        self.vars = {
            o.name: tk.BooleanVar(value=(o.name in RECOMMENDED_20))
            for o in self.observations
        }

        self._build()
        self.preview()

    def _build(self):
        left=ttk.Frame(self.root,padding=6,width=235)
        left.pack(side=tk.LEFT,fill=tk.Y)
        left.pack_propagate(False)
        right=ttk.Frame(self.root,padding=8)
        right.pack(side=tk.RIGHT,fill=tk.BOTH,expand=True)

        ttk.Label(left,text="気象通報データ").pack(anchor="w")

        report_row = ttk.Frame(left)
        report_row.pack(fill=tk.X, pady=(2,4))

        self.report_combo = ttk.Combobox(
            report_row,
            textvariable=self.report_var,
            values=[label for label, _ in self.report_options],
            state="readonly",
            width=16,
        )
        self.report_combo.pack(fill=tk.X, expand=True)

        ttk.Button(
            left,
            text="読込",
            command=self.load_selected_report,
        ).pack(fill=tk.X, pady=(0,5))

        ttk.Checkbutton(
            left,
            text="等圧線ヒントを表示（＋・気圧）",
            variable=self.show_isobar_hints_var,
            command=self.preview,
        ).pack(anchor="w", pady=(0,7))

        buttons=ttk.Frame(left); buttons.pack(fill=tk.X,pady=(0,8))
        ttk.Button(buttons,text="おすすめ20",command=self.recommended).pack(side=tk.TOP,fill=tk.X,pady=(0,3))
        row2=ttk.Frame(buttons); row2.pack(fill=tk.X)
        ttk.Button(row2,text="全選択",command=self.all_on).pack(side=tk.LEFT,fill=tk.X,expand=True,padx=(0,2))
        ttk.Button(row2,text="全解除",command=self.all_off).pack(side=tk.LEFT,fill=tk.X,expand=True,padx=(2,0))

        self.count=ttk.Label(left,text="")
        self.count.pack(anchor="w",pady=(0,6))

        ttk.Label(
            left,
            text="☑ = 生徒が自分で記入\n□ = 観測記号を印刷済み",
            foreground="#333"
        ).pack(anchor="w",pady=(0,6))

        canvas=tk.Canvas(left,width=205,height=650,highlightthickness=0)
        sb=ttk.Scrollbar(left,orient="vertical",command=canvas.yview)
        self.station_frame=ttk.Frame(canvas)
        self.station_frame.bind(
            "<Configure>",
            lambda e:canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0,0),window=self.station_frame,anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side=tk.LEFT,fill=tk.BOTH,expand=True)
        sb.pack(side=tk.RIGHT,fill=tk.Y)

        # マウスホイールでも地点選択欄をスクロールできるようにする。
        def _on_mousewheel(event):
            if getattr(event, "delta", 0):
                canvas.yview_scroll(int(-event.delta / 120), "units")
            elif getattr(event, "num", None) == 4:
                canvas.yview_scroll(-1, "units")
            elif getattr(event, "num", None) == 5:
                canvas.yview_scroll(1, "units")

        canvas.bind("<MouseWheel>", _on_mousewheel)
        canvas.bind("<Button-4>", _on_mousewheel)
        canvas.bind("<Button-5>", _on_mousewheel)
        self.station_frame.bind("<MouseWheel>", _on_mousewheel)

        self._build_station_checkboxes()

        actions=ttk.Frame(right)
        actions.pack(fill=tk.X,pady=(0,5))
        ttk.Button(actions,text="プレビュー更新",command=self.preview).pack(side=tk.LEFT,padx=(0,6))
        ttk.Button(actions,text="PDF保存",command=self.save_pdf).pack(side=tk.LEFT,padx=6)
        status = []
        status.append("jpweatherplot: OK" if JPWEATHERPLOT_AVAILABLE else "jpweatherplot: 未導入")
        status.append("MetPy: OK" if METPY_AVAILABLE else "MetPy: 未使用")
        ttk.Label(actions, text=" / ".join(status)).pack(side=tk.RIGHT)

        self.fig=Figure(figsize=(11.5,7.2),dpi=100)
        self.canvas_plot=FigureCanvasTkAgg(self.fig,master=right)
        self.canvas_plot.get_tk_widget().pack(fill=tk.BOTH,expand=True)

        # ------------------------------------------------------------
        # 軽量化:
        #   memo      = 可変
        #   map_bg    = 固定（地図・河川・地域名・空○・地点名）
        #   map_fg    = 可変（観測記号・気温・気圧・富士山枠）
        # ------------------------------------------------------------
        gs=self.fig.add_gridspec(
            1,2,width_ratios=[.24,.76],
            left=.015,right=.99,top=.95,bottom=.03,wspace=.025
        )
        self.memo_ax=self.fig.add_subplot(gs[0,0])
        self.map_bg_ax=self.fig.add_subplot(
            gs[0,1], projection=MAP_CRS, label="map_background"
        )
        self.map_fg_ax=self.fig.add_subplot(
            gs[0,1], projection=MAP_CRS, label="map_foreground"
        )
        _setup_overlay_axis(self.map_fg_ax)

        draw_map_background(self.map_bg_ax)
        self.fig.suptitle("気象通報 - 天気図作成シート",fontsize=11)

        # 固定背景を一度だけレンダリングして画像として保持。
        self.canvas_plot.draw()
        self._preview_background = self.canvas_plot.copy_from_bbox(self.fig.bbox)

        # ウィンドウサイズ変更後だけキャッシュを作り直す。
        self._resize_after_id = None
        def _schedule_cache_refresh(event=None):
            if self._resize_after_id is not None:
                try:
                    self.root.after_cancel(self._resize_after_id)
                except Exception:
                    pass
            self._resize_after_id = self.root.after(
                250, self._refresh_preview_background
            )

        self.canvas_plot.get_tk_widget().bind(
            "<Configure>", _schedule_cache_refresh, add="+"
        )

    def selected_names(self):
        return {n for n,v in self.vars.items() if v.get()}


    def _refresh_preview_background(self):
        """リサイズ時などに固定背景キャッシュを作り直す。"""
        self._resize_after_id = None

        # 可変レイヤーは一旦空にして固定背景だけをキャッシュする。
        self.memo_ax.clear()
        self.memo_ax.axis("off")
        self.map_fg_ax.clear()
        _setup_overlay_axis(self.map_fg_ax)

        self.canvas_plot.draw()
        self._preview_background = self.canvas_plot.copy_from_bbox(self.fig.bbox)

        # 現在の選択内容をもう一度重ねる。
        self.preview()


    def _build_station_checkboxes(self):
        for child in self.station_frame.winfo_children():
            child.destroy()

        # 国内は従来の地域区分、国外はすべて「日本以外」にまとめる。
        grouped = {}
        order = []
        for o in self.observations:
            region = "日本以外" if o.station.region in FOREIGN_REGIONS else o.station.region
            if region not in grouped:
                grouped[region] = []
                order.append(region)
            grouped[region].append(o)

        for region in order:
            box = ttk.LabelFrame(self.station_frame, text=region, padding=5)
            box.pack(fill=tk.X, pady=3)

            for o in grouped[region]:
                ttk.Checkbutton(
                    box,
                    text=o.name,
                    variable=self.vars[o.name],
                ).pack(anchor="w")

    def load_selected_report(self):
        label = self.report_var.get()
        url = self.report_map.get(label)

        if not url:
            messagebox.showerror("エラー", "選択した気象通報データのURLが見つかりません。")
            return

        try:
            # 気象通報原稿は1回だけ取得する
            text = load_tsuhou_text_url(url)

            # 各地の観測データ
            observations = parse_tsuhou_text(text)

            # 漁業気象で伝えられる等圧線通過点
            isobar_hints = parse_isobar_hints(text)

        except Exception as e:
            messagebox.showerror("読込エラー", str(e))
            return

        if not observations:
            messagebox.showerror("読込エラー", "観測データを取得できませんでした。")
            return

        # 現在のチェック状態をできるだけ引き継ぐ
        old_selected = self.selected_names()

        self.observations = observations
        self.isobar_hints = isobar_hints
        self.date_var.set(label)

        self.vars = {
            o.name: tk.BooleanVar(
                value=(o.name in old_selected if old_selected else o.name in RECOMMENDED_20)
            )
            for o in self.observations
        }

        self._build_station_checkboxes()
        self.preview()

    def recommended(self):
        for o in self.observations:
            self.vars[o.name].set(o.name in RECOMMENDED_20)

    def all_on(self):
        for v in self.vars.values(): v.set(True)

    def all_off(self):
        for v in self.vars.values(): v.set(False)

    def preview(self):
        sel=self.selected_names()
        self.count.config(
            text=f"生徒が記入: {len(sel)}地点 / 印刷済み: {len(self.observations)-len(sel)}地点"
        )

        selected=[o for o in self.observations if o.name in sel]

        # 固定背景を復元。Cartopyの海岸線・国境・河川等は再描画しない。
        if getattr(self, "_preview_background", None) is None:
            self.canvas_plot.draw()
            self._preview_background = self.canvas_plot.copy_from_bbox(self.fig.bbox)

        self.canvas_plot.restore_region(self._preview_background)

        # 左メモ欄だけ更新
        self.memo_ax.clear()
        draw_memo_table(self.memo_ax,selected,self.date_var.get())

        # 地図の可変レイヤーだけ更新
        self.map_fg_ax.clear()
        _setup_overlay_axis(self.map_fg_ax)
        draw_map_overlay(
            self.map_fg_ax,
            self.observations,
            sel,
            isobar_hints=(
                self.isobar_hints
                if self.show_isobar_hints_var.get()
                else []
            ),
        )

        renderer=self.canvas_plot.get_renderer()
        self.memo_ax.draw(renderer)
        self.map_fg_ax.draw(renderer)

        # TkAgg の blit で必要部分を画面へ反映
        self.canvas_plot.blit(self.fig.bbox)

    def save_pdf(self):
        sel=self.selected_names()
        if not sel:
            messagebox.showwarning("確認","少なくとも1地点は生徒記入地点にしてください。")
            return
        path=filedialog.asksaveasfilename(
            title="PDFを保存",
            defaultextension=".pdf",
            filetypes=[("PDF","*.pdf")],
            initialfile="kishou_tsuhou_sheet_v27_4_domestic_furigana.pdf"
        )
        if not path: return
        try:
            fig=make_sheet(
                self.observations,
                sel,
                self.date_var.get(),
                isobar_hints=(
                    self.isobar_hints
                    if self.show_isobar_hints_var.get()
                    else []
                ),
            )
            fig.savefig(path,format="pdf",facecolor="white")
            plt.close(fig)
            messagebox.showinfo("保存完了",f"保存しました\n{path}")
        except Exception as e:
            messagebox.showerror("エラー",str(e))


def main():
    root=tk.Tk()
    App(root)
    root.mainloop()

if __name__=="__main__":
    main()
