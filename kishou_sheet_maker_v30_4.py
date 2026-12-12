#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
気象通報教材 - 記入用シートメーカー v30.4 歴史的気象現象対応版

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
            color="0.58",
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


def missing(value):
    if value is None or str(value).strip().lower() in ("", "none", "nan", "不明", "欠測", "天気不明"):
        return True
    try:
        return not np.isfinite(float(value))
    except (ValueError, TypeError):
        return False


def wind_available(obs):
    if missing(obs.wind_force):
        return False
    return float(obs.wind_force) == 0 or not missing(obs.wind_direction)


def weather_for_map(value):
    return "不明" if missing(value) else value


def memo_value(value):
    if missing(value):
        return "不明"
    try:
        return f"{float(value):g}"
    except (ValueError, TypeError):
        return str(value)


def memo_wind(obs):
    if not wind_available(obs):
        return "不明"
    if float(obs.wind_force) == 0:
        return "静穏"
    direction = SPEECH_DIRECTIONS.get(str(obs.wind_direction).upper(), str(obs.wind_direction))
    return f"{direction} {memo_value(obs.wind_force)}"


def memo_fields(obs, answer=False):
    """通常・別紙共通。通報対象外と欠測を区別する。"""
    if obs.name == "富士山":
        return ["―", "―", "―", memo_value(obs.temperature) if answer else ""]
    if not answer:
        return ["", "", "", ""]
    return [memo_wind(obs), "天気不明" if missing(obs.weather) else str(obs.weather),
            memo_value(obs.pressure), memo_value(obs.temperature)]


def draw_prefilled_station(ax, obs):
    """未選択地点: jpweatherplot で観測記号一式を印刷する。"""
    ensure_jpweatherplot()

    # 欠測した風だけを省略し、残りの観測値は保持する。
    if not wind_available(obs) or missing(obs.wind_direction):
        from jpweatherplot.weather import add_weather_symbol
        x, y = ax.projection.transform_point(obs.lon, obs.lat, DATA_CRS)
        add_weather_symbol(ax, x, y, weather_for_map(obs.weather),
                           radius=STATION_SYMBOL_RADIUS_PT,
                           line_width=STATION_SYMBOL_LINE_WIDTH,
                           modifier_fontsize=STATION_MODIFIER_FONTSIZE,
                           zorder=20)
        for value, offset, align, pressure in (
            (obs.temperature, (-5.5, 4.8), "right", False),
            (obs.pressure, (5.5, 4.8), "left", True),
        ):
            if missing(value):
                continue
            n = int(round(float(value)))
            label = f"{n % 100:02d}" if pressure else str(n)
            ax.annotate(label, (x, y), xytext=offset,
                        textcoords="offset points", ha=align, va="bottom",
                        fontsize=STATION_VALUE_FONTSIZE, zorder=21)
        return

    add_station_model_geo(
        ax,
        obs.lon,
        obs.lat,
        weather=weather_for_map(obs.weather),
        wind_direction=obs.wind_direction,
        wind_force=obs.wind_force,
        temperature=None if missing(obs.temperature) else obs.temperature,
        pressure=None if missing(obs.pressure) else obs.pressure,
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
        and not missing(fuji_obs.temperature)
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
        linewidth=0.55, edgecolor="0.45", zorder=2
    )
    ax.add_feature(
        cfeature.BORDERS.with_scale("50m"),
        linewidth=0.3, edgecolor="0.72", linestyle=":", zorder=2
    )
    ax.add_feature(
        cfeature.RIVERS.with_scale("50m"),
        linewidth=0.45,
        edgecolor="0.68",
        alpha=0.95,
        zorder=1.8,
    )

    gl = ax.gridlines(
        crs=DATA_CRS,
        draw_labels=True,
        x_inline=False,
        y_inline=False,
        linewidth=0.3,
        color="0.85",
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

            if not (np.isfinite(x) and np.isfinite(y) and MAP_XLIM[0] < x < MAP_XLIM[1] and MAP_YLIM[0] < y < MAP_YLIM[1]):
                continue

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
                annotation_clip=True,
                clip_on=True,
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

def _draw_observation_memo_table(ax, observations, *, title, y_top, y_bottom, answer=False):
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
        reading = DOMESTIC_STATION_FURIGANA.get(obs.name) if not is_foreign_observation(obs) or obs.name in ("父島", "南鳥島", "富士山") else None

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

        for value, (_, x0, x1) in zip(memo_fields(obs, answer), cols[1:]):
            ax.text((x0+x1)/2, y, value, fontsize=min(5.6, 5.6*row_h/.025, 22/max(len(value),1)), ha="center", va="center")

    return table_bottom


def draw_memo_table(ax, selected, date_text, answer=False):
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    ax.text(.02, .975, "気象通報メモ欄", fontsize=12, weight="bold", va="top")
    ax.text(.02, .94, date_text, fontsize=9, va="top")
    ax.text(
        .02, .908,
        "選択地点の観測データ（解答）" if answer else "チェックした地点だけを聞き取り、右の空欄地点へ記入する。",
        fontsize=7.0, va="top"
    )

    domestic = [o for o in selected if not is_foreign_observation(o) and o.name != "富士山"]
    foreign = [o for o in selected if is_foreign_observation(o)]
    fuji = [o for o in selected if o.name == "富士山"]
    if foreign:
        # 放送末尾の国内地点と富士山を最後に置く。
        tail = [o for name in ("父島", "南鳥島") for o in domestic if o.name == name]
        domestic = [o for o in domestic if o.name not in ("父島", "南鳥島")]
        foreign += tail + fuji
    else:
        domestic += fuji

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
            y_bottom=domestic_bottom, answer=answer,
        )

        foreign_top = domestic_bottom - .045
        foreign_bottom = max(.285, foreign_top - foreign_h)
        last_bottom = _draw_observation_memo_table(
            ax, foreign,
            title="日本以外・国内末尾地点" if any(o.name in ("父島", "南鳥島", "富士山") for o in foreign) else "日本以外",
            y_top=foreign_top,
            y_bottom=foreign_bottom, answer=answer,
        )
    else:
        last_bottom = _draw_observation_memo_table(
            ax, domestic,
            title="国内",
            y_top=table_top,
            y_bottom=.30, answer=answer,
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


MEMO_SPLIT_THRESHOLD = 20

def make_memo_page(selected, date_text, answer=False):
    fig = plt.figure(figsize=A4_LANDSCAPE_INCH, dpi=120)
    fig.text(.04,.96,"気象通報メモ欄" + ("（解答）" if answer else ""),fontsize=15,weight="bold",va="top")
    fig.text(.04,.925,date_text,fontsize=10,va="top")
    tail_names = ("父島", "南鳥島", "富士山")
    ordered = [o for o in selected if not is_foreign_observation(o) and o.name not in tail_names] + [o for o in selected if is_foreign_observation(o) and o.name not in tail_names]
    ordered += [o for name in tail_names for o in selected if o.name == name]
    n = (len(ordered)+1)//2
    for x, group in zip((.035,.515),(ordered[:n],ordered[n:])):
        ax=fig.add_axes([x,.17,.45,.71]); ax.set(xlim=(0,1),ylim=(0,1)); ax.axis("off")
        edges=[0,.27,.51,.69,.85,1]
        row=1/28
        for j,label in enumerate(("地点","風向・風力","天気","気圧","気温")):
            ax.text((edges[j]+edges[j+1])/2,1-row/2,label,ha="center",va="center",fontsize=9,weight="bold")
        for i,o in enumerate(group):
            y=1-row*(i+1.5)
            reading=DOMESTIC_STATION_FURIGANA.get(o.name)
            ax.text(.012,y-row*.16 if reading else y,o.name,fontsize=8.5,va="center")
            if reading: ax.text(.012,y+row*.24,reading,fontsize=5,va="center")
            for j,v in enumerate(memo_fields(o, answer),1):
                ax.text((edges[j]+edges[j+1])/2,y,v,fontsize=min(8.5,30/max(len(v),1)),ha="center",va="center")
        bottom=1-row*(len(group)+1)
        for x0 in edges: ax.plot([x0,x0],[bottom,1],color=".45",lw=.5,clip_on=False)
        for i in range(len(group)+2): ax.plot([0,1],[1-i*row]*2,color=".55",lw=.5,clip_on=False)
    ax=fig.add_axes([.035,.035,.93,.11]); ax.set(xlim=(0,1),ylim=(0,1)); ax.axis("off")
    ax.text(0,1,"高・低気圧、台風、前線、等圧線など",fontsize=9,va="top")
    for y in (.1,.45,.8): ax.plot([0,1],[y,y],color=".65",lw=.5)
    return fig


def make_sheet(observations, selected_names, date_text, isobar_hints=None, chart=None, flip_fronts=False, hint_chart=None, *, historical_answer=False):
    selected=[o for o in observations if o.name in selected_names]
    answer = chart is not None or historical_answer

    fig=plt.figure(figsize=A4_LANDSCAPE_INCH,dpi=120)
    gs=fig.add_gridspec(
        1,2,width_ratios=[0.24,0.76],
        left=.015,right=.992,top=.965,bottom=.025,wspace=.025
    )
    split = len(selected)>MEMO_SPLIT_THRESHOLD
    if split:
        map_ax=fig.add_axes([.025,.04,.95,.89],projection=MAP_CRS)
        fig.text(.025,.94,date_text,fontsize=9)
    else:
        memo_ax=fig.add_subplot(gs[0,0])
        map_ax=fig.add_subplot(gs[0,1],projection=MAP_CRS)
        draw_memo_table(memo_ax,selected,date_text,answer=answer)
    draw_map(map_ax,observations,set() if answer else selected_names,isobar_hints=None if answer else isobar_hints)
    if hint_chart is not None and chart is None:
        draw_faint_chart(map_ax, hint_chart, observations)
        fig.text(.025,.015,"気圧配置の下書き：気象庁 VZSA50（12時）",fontsize=6)
    if chart is not None:
        map_ax.set_title("天気図（解答）", fontsize=11, pad=7)
        draw_xml_overlay(map_ax,chart,observations=observations,flip=flip_fronts)
        if split: fig.text(.025,.015,"出典：気象庁 VZSA50（12時）",fontsize=6)
        else: memo_ax.text(.02,.015,"出典：気象庁 VZSA50（12時）",fontsize=6)

    fig.suptitle("気象通報 - 天気図作成シート" + ("（解答）" if answer else ""),fontsize=12.5,y=.988)
    return fig


# ============================================================
# 5. GUI
# ============================================================


from pathlib import Path
from urllib.request import urlopen
import xml.etree.ElementTree as ET
import re
import json
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))
FEED = "https://www.data.jma.go.jp/developer/xml/feed/regular_l.xml"
CACHE = Path(__file__).resolve().parent / "jma_xml_cache"

def target_date(label):
    # Accept Japanese and ISO-style date labels; never infer missing year.
    m = re.search(r"(\d{4})[年/.-]\s*(\d{1,2})[月/.-]\s*(\d{1,2})", label)
    if not m:
        raise ValueError(f"日付を判定できません: {label}")
    return datetime(*map(int,m.groups()),12,tzinfo=JST)

def chart_time(data):
    root = ET.fromstring(data)
    value = root.findtext(".//{*}TargetDateTime")
    if not value: raise ValueError("実況日時がありません")
    dt = datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None: raise ValueError("実況日時にタイムゾーンがありません")
    return dt.astimezone(JST)

def get_chart(label):
    target = target_date(label)
    CACHE.mkdir(exist_ok=True)
    path = CACHE / target.strftime("VZSA50_%Y%m%d_%H%M.xml")
    if path.exists():
        if chart_time(path.read_bytes()) != target: raise ValueError("キャッシュの実況日時が不一致です")
        return load_chart(str(path))
    with urlopen(FEED,timeout=30) as response:
        root = ET.fromstring(response.read())
    urls = {e.get("href", "") for e in root.findall(".//{*}entry/{*}link")}
    # Narrow by UTC publication date (normally same day for noon JST).
    stamp = target.strftime("%Y%m%d")
    urls = sorted((u for u in urls if "_VZSA50_" in u and u.startswith("https://www.data.jma.go.jp/developer/xml/data/") and u.rsplit("/",1)[-1].startswith(stamp)), reverse=True)
    for url in urls:
        with urlopen(url,timeout=30) as response: data=response.read()
        if chart_time(data) != target: continue
        tmp=path.with_suffix(".tmp")
        tmp.write_bytes(data)
        chart=load_chart(str(tmp))
        tmp.replace(path)
        return chart
    raise ValueError(f"{target:%Y/%m/%d %H:%M} のVZSA50が見つかりません。別日時では代用しません。")

def load_chart(source):
    if source.startswith(('https://', 'http://')):
        with urlopen(source, timeout=30) as response:
            data = response.read()
    else:
        data = Path(source).read_bytes()
    # Also accept text copied from a browser's XML viewer.
    start = data.find(b'<Report')
    end = data.rfind(b'</Report>')
    if start < 0 or end < 0:
        raise ValueError('Complete Report XML not found')
    root = ET.fromstring(data[start:end+len(b'</Report>')])
    contours = []
    for part in root.findall('.//{*}IsobarPart'):
        pressure = int(part.find('{*}Pressure').text)
        for line in part.findall('{*}Line'):
            points = []
            for token in (line.text or '').strip().split('/'):
                if not token.strip():
                    continue
                m = re.fullmatch(r'([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)', token.strip())
                if not m:
                    raise ValueError(f'Invalid coordinate: {token}')
                lat, lon = map(float, m.groups())
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ValueError(f'Out of range: {token}')
                points.append((lon, lat))
            if len(points) >= 2:
                contours.append((pressure, points))
    if not contours:
        raise ValueError('No IsobarPart found')
    centers, fronts = [], []
    def coords(text):
        return [(float(b),float(a)) for a,b in re.findall(r'([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)',text or '')]
    for prop in root.findall('.//{*}Property'):
        kind=prop.findtext('{*}Type')
        part=prop.find('{*}CenterPart')
        if part is not None:
            pos=coords(part.findtext('{*}Coordinate'))
            speed=next((e for e in part.findall('{*}Speed') if e.get('unit')=='km/h'),None)
            if pos:
                centers.append((kind,pos[0],part.findtext('{*}Pressure'),part.findtext('{*}Direction'),speed.text if speed is not None else None,speed.get('description','') if speed is not None else ''))
        if kind and '前線' in kind:
            for line in prop.findall('.//{*}CoordinatePart/{*}Line'):
                pts=coords(line.text)
                if len(pts)>1: fronts.append((kind,pts))
    return root.findtext('.//{*}TargetDateTime'), contours, centers, fronts


def draw_xml_overlay(ax, chart, mono=True, flip=False, observations=()):
    date, contours, centers, fronts = chart
    fig=ax.figure
    crs=ax.projection
    geo=DATA_CRS
    xmin,xmax=ax.get_xlim(); ymin,ymax=ax.get_ylim()
    labels=[]
    station_positions=[]
    for obs in observations:
        if obs.name == "富士山": continue
        x,y=crs.transform_point(obs.lon,obs.lat,geo)
        if xmin<x<xmax and ymin<y<ymax: station_positions.append((x,y))
    for _,(lon,lat),*rest in centers:
        x,y=crs.transform_point(lon,lat,geo)
        if xmin<x<xmax and ymin<y<ymax: labels.append((x,y))
    for p, points in contours:
        lon,lat=np.asarray(points).T
        # Project directly; avoids a spurious line across the date line.
        xy=crs.transform_points(geo,lon,lat)[:,:2]
        x,y=xy.T
        ax.plot(x,y,color='black',lw=.92 if p%20==0 else .44,ls='--' if p%4 else '-',zorder=3)
        inside=np.flatnonzero((x>xmin+.035*(xmax-xmin))&(x<xmax-.035*(xmax-xmin))&(y>ymin+.035*(ymax-ymin))&(y<ymax-.035*(ymax-ymin)))
        if not len(inside): continue
        # Prefer middle of visible portion, avoid nearby labels.
        for i in sorted(inside,key=lambda i:abs(i-inside[len(inside)//2])):
            if all(((x[i]-a)/(xmax-xmin))**2+((y[i]-b)/(ymax-ymin))**2>.035**2 for a,b in labels) and all(((x[i]-a)/(xmax-xmin))**2+((y[i]-b)/(ymax-ymin))**2>.030**2 for a,b in station_positions):
                ax.text(x[i],y[i],str(p),fontsize=5.5,ha='center',va='center',bbox=dict(facecolor='white',edgecolor='none',pad=.6),zorder=4,clip_on=True)
                labels.append((x[i],y[i])); break
    from matplotlib.patches import Polygon
    from pyproj import Geod
    geod=Geod(ellps='WGS84')
    ax.apply_aspect()
    scale=fig.dpi/120.0
    colors={'寒冷前線':'#1764bf','温暖前線':'#c52d36','閉塞前線':'#813b9c','停滞前線':'#555555'}
    for kind,pts in fronts:
        if kind not in colors: continue
        lon,lat=np.asarray(pts).T
        xy=crs.transform_points(geo,lon,lat)[:,:2]
        ax.plot(*xy.T,color='black' if mono else colors[kind],lw=.8,zorder=5)
        # Symbols sized in display pixels, independent of projection scale.
        pix=ax.transData.transform(xy)
        ds=np.linalg.norm(np.diff(pix,axis=0),axis=1)
        dist=np.r_[0,np.cumsum(ds)]
        for j,d in enumerate(np.arange(12*scale,dist[-1],24*scale)):
            i=min(np.searchsorted(dist,d,side='right')-1,len(ds)-1)
            if ds[i]<1e-8: continue
            u=(pix[i+1]-pix[i])/ds[i]; n=np.array([-u[1],u[0]])
            reverse = kind in ("寒冷前線", "停滞前線")
            if flip: reverse = not reverse
            if reverse: n=-n
            c=pix[i]+u*(d-dist[i]); cold=kind=='寒冷前線' or (kind in ('閉塞前線','停滞前線') and j%2==0)
            if kind=='停滞前線' and not cold: n=-n
            col='black' if mono else (colors[kind] if kind!='停滞前線' else colors['寒冷前線' if cold else '温暖前線'])
            if cold: vertices=np.array([c-4.5*scale*u,c+4.5*scale*u,c+6*scale*n])
            else:
                theta=np.linspace(0,np.pi,20); vertices=c+4.5*scale*np.cos(theta)[:,None]*u+4.5*scale*np.sin(theta)[:,None]*n
            ax.add_patch(Polygon(ax.transData.inverted().transform(vertices),closed=True,facecolor=col,edgecolor=col,linewidth=.4,zorder=6,clip_on=True))
    for kind,(lon,lat),p,direction,speed,desc in centers:
        x,y=crs.transform_point(lon,lat,geo)
        if not (xmin<x<xmax and ymin<y<ymax): continue
        high=kind=='高気圧'; col='black' if mono else ('#1764bf' if high else '#c52d36')
        symbol={'高気圧':'高','低気圧':'低','低圧部':'低圧部','熱帯低気圧':'熱低','台風':'台風'}.get(kind,'?')
        ax.plot(x,y,marker='x',ms=5,mew=.9,color=col,zorder=8)
        ax.annotate(symbol,(x,y),xytext=(0,8),textcoords='offset points',ha='center',fontsize=8,fontweight='bold',color=col,zorder=9,clip_on=True)
        ax.annotate(p or '',(x,y),xytext=(0,-13),textcoords='offset points',ha='center',fontsize=6,color=col,zorder=9,clip_on=True,bbox=dict(fc='white',ec='none',pad=.3))
        motion=(speed+' km/h') if speed and speed.strip().isdigit() else {'ゆっくり':'ゆっくり','ほとんど停滞':'ほとんど停滞','停滞':'停滞'}.get(desc,'')
        if direction and re.fullmatch(r"[+-]?\d+(?:\.\d+)?", direction) and desc not in ('停滞','ほとんど停滞') and not (speed and speed.strip() == '0'):
            lo,la,_=geod.fwd(lon,lat,float(direction),100000)
            xx,yy=crs.transform_point(lo,la,geo)
            origin=ax.transData.transform((x,y))
            v=ax.transData.transform((xx,yy))-origin
            v=v/max(np.linalg.norm(v),1e-9)
            # Offset in physical points; retain the true center marker.
            pt=fig.dpi/72
            start=origin+v*16*pt
            end=start+v*14*pt
            # Keep the arrow near its center even at map edges.
            bb=ax.bbox
            shift=np.zeros(2)
            for k,low,high in ((0,bb.x0,bb.x1),(1,bb.y0,bb.y1)):
                lo2=min(start[k],end[k]); hi2=max(start[k],end[k])
                if lo2<low+5*pt: shift[k]=low+5*pt-lo2
                elif hi2>high-5*pt: shift[k]=high-5*pt-hi2
            start+=shift; end+=shift
            inv=ax.transData.inverted()
            # Arrow dimensions are explicit physical points, not mutation-scale multipliers.
            n=np.array([-v[1],v[0]])
            neck=end-v*5*pt
            vertices=np.array([start+n*1.3*pt,neck+n*1.3*pt,
                               neck+n*3*pt,end,neck-n*3*pt,
                               neck-n*1.3*pt,start-n*1.3*pt])
            ax.add_patch(Polygon(inv.transform(vertices),closed=True,
                                 facecolor='white',edgecolor=col,linewidth=.7,
                                 zorder=8,clip_on=True))
            if motion:
                normal=np.array([-v[1],v[0]])
                if normal[1]<0: normal=-normal
                pos=(start+end)/2+normal*7*pt
                ax.annotate(motion,inv.transform(pos),ha='center',va='center',fontsize=5.5,color=col,clip_on=True,zorder=9,bbox=dict(fc='white',ec='none',pad=.2))
        elif motion: ax.annotate(motion,(x,y),xytext=(10,0),textcoords='offset points',fontsize=5.5,color=col,clip_on=True,zorder=9)




def draw_faint_chart(ax, chart, observations):
    before = set(ax.get_children())
    draw_xml_overlay(ax, chart, observations=observations)
    for artist in ax.get_children():
        if artist in before:
            continue
        artist.set_alpha(.30)
        artist.set_zorder(2.5 + artist.get_zorder() * .1)
        if hasattr(artist, "get_bbox_patch"):
            patch = artist.get_bbox_patch()
            if patch is not None:
                patch.set_facecolor("none")
                patch.set_edgecolor("none")


# macOS say を非同期で実行する読み上げ試験機能
import subprocess
import shutil
import math

SPEECH_DIRECTIONS = dict(zip("N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW".split(), "北 北北東 北東 東北東 東 東南東 南東 南南東 南 南南西 南西 西南西 西 西北西 北西 北北西".split()))
SPEECH_READINGS = dict(zip("北 北北東 北東 東北東 東 東南東 南東 南南東 南 南南西 南西 西南西 西 西北西 北西 北北西".split(), "きた ほくほくとう ほくとう とうほくとう ひがし とうなんとう なんとう なんなんとう みなみ なんなんせい なんせい せいなんせい にし せいほくせい ほくせい ほくほくせい".split()))

def speech_line(o, spoken=False):
    def number(v, unit):
        try:
            n=float(v)
            if math.isfinite(n):
                return ("マイナス" if n<0 else "")+f"{abs(n):g}"+unit
        except (ValueError, TypeError):
            pass
        return "不明"
    name=DOMESTIC_STATION_FURIGANA.get(o.name,o.name) if spoken else o.name
    if o.name == "富士山":
        return f"{name}では、気温{number(o.temperature,'度')}。"
    d=SPEECH_DIRECTIONS.get(str(o.wind_direction).upper(),o.wind_direction)
    if spoken: d=SPEECH_READINGS.get(d,d)
    if not wind_available(o):
        wind="風向・風力不明"
    elif float(o.wind_force)==0 or str(d).upper() in ("CALM","静穏"):
        wind="静穏"
    else:
        wind=f"{d}の風、風力{number(o.wind_force,'')}"
    weather="天気不明" if missing(o.weather) else o.weather
    return f"{name}では、{wind}、{weather}、気圧{number(o.pressure,'ヘクトパスカル')}、気温{number(o.temperature,'度')}。"



# 原文表示と音声用テキストを分離する。全角英数字にも対応。
import unicodedata

def normalize_speech(text):
    text=unicodedata.normalize("NFKC", text)
    text=re.sub(r"h\s*p\s*a", "ヘクトパスカル", text, flags=re.I)
    text=re.sub(r"(\d+(?:\.\d+)?)\s*km\s*/\s*h\b", r"時速\1キロメートル", text, flags=re.I)
    text=re.sub(r"(\d+(?:\.\d+)?)\s*m\s*/\s*s\b", r"秒速\1メートル", text, flags=re.I)
    text=re.sub(r"km\b", "キロメートル", text, flags=re.I)
    text=re.sub(r"°\s*C", "度", text, flags=re.I)
    text=re.sub(r"[−ー-]\s*(?=\d)", "マイナス", text)
    for name, reading in sorted(DOMESTIC_STATION_FURIGANA.items(), key=lambda x:-len(x[0])):
        text=re.sub(r"[ \t　]*".join(map(re.escape,name)), reading, text)
    for direction, reading in sorted(SPEECH_READINGS.items(), key=lambda x:-len(x[0])):
        if len(direction)>1:
            text=text.replace(direction,reading)
    for word, reading in {"北緯":"ほくい","南緯":"なんい","東経":"とうけい","西経":"せいけい","風力":"ふうりょく","等圧線":"とうあつせん","停滞前線":"ていたいぜんせん","通って":"とおって"}.items():
        text=text.replace(word,reading)
    return text

def raw_speech_blocks(raw, station_names):
    """地点・文末・見出しを境界にし、紙面上の折り返しは連結する。"""
    names=sorted(set(station_names)|{"青島","上海","浦川"},key=len,reverse=True)
    station_start=re.compile(r"^(?:"+"|".join(r"[ \t　]*".join(map(re.escape,n)) for n in names)+r")(?:[ \t　、,:：]|では|の|$)") if names else None
    heading=re.compile(r"^(?:初めに|はじめに|次に|つぎに|最後に|船舶の報告|各地の天気|漁業気象|以上)")
    blocks=[]; pending=""
    def flush():
        nonlocal pending
        if pending.strip(): blocks.append(pending.strip())
        pending=""
    for line in raw.splitlines():
        line=line.strip()
        if not line: continue
        if (station_start and station_start.match(line)) or heading.match(line): flush()
        # 句点だけで分割。読点や座標列では停止しない。
        for part in re.findall(r"[^。！？]+[。！？]*|[。！？]+",line):
            pending += part
            if part.endswith(("。","！","？")): flush()
    flush()
    return blocks

class SpeechWindow:
    def __init__(self, app):
        self.app=app
        self.obs=list(app.observations)
        self.selected=set(app.selected_names())
        self.raw=app.raw_report
        self.label=app.date_var.get()
        self.win=tk.Toplevel(app.root)
        self.win.title("気象通報プレーヤー — "+self.label)
        self.win.geometry("820x640")
        self.win.protocol("WM_DELETE_WINDOW",self.close)
        self.proc=None; self.job=None; self.index=0; self.rep=0; self.running=False
        self.mode=tk.StringVar(value="選択地点")
        self.rate=tk.IntVar(value=170); self.pause=tk.IntVar(value=2); self.repeat=tk.IntVar(value=1)
        bar=ttk.Frame(self.win,padding=8); bar.pack(fill="x")
        for m in ("選択地点","全地点","気象庁原文"):
            ttk.Radiobutton(bar,text=m,value=m,variable=self.mode,command=self.refresh).pack(side="left")
        settings=ttk.Frame(self.win,padding=8); settings.pack(fill="x")
        for label,var,lo,hi in [("速度（語/分）",self.rate,80,300),("間隔（秒）",self.pause,0,60),("回数",self.repeat,1,3)]:
            ttk.Label(settings,text=label).pack(side="left")
            ttk.Spinbox(settings,from_=lo,to=hi,textvariable=var,width=5).pack(side="left",padx=(2,12))
        controls=ttk.Frame(self.win,padding=8); controls.pack(fill="x")
        for label,fn in [("再生",self.play),("停止",self.stop),("前へ",lambda:self.move(-1)),("次へ",lambda:self.move(1)),("原稿保存",self.save)]:
            ttk.Button(controls,text=label,command=fn).pack(side="left",padx=3)
        self.status=ttk.Label(self.win,padding=8); self.status.pack(fill="x")
        ttk.Label(self.win,text="原稿をクリックして開始位置を選択（再生中は停止します）").pack(anchor="w",padx=8)
        reader=ttk.Frame(self.win); reader.pack(fill="both",expand=True,padx=8,pady=8)
        scroll=ttk.Scrollbar(reader,orient="vertical"); scroll.pack(side="right",fill="y")
        self.text=tk.Text(reader,wrap="word",font=("TkDefaultFont",14),yscrollcommand=scroll.set,cursor="hand2")
        self.text.pack(side="left",fill="both",expand=True)
        scroll.configure(command=self.text.yview)
        self.text.bind("<Button-1>",self.select_line)
        self.text.tag_configure("current",background="#dceaf7")
        self.refresh()
    def refresh(self):
        self.stop(); self.index=0
        if self.mode.get()=="気象庁原文":
            self.lines=raw_speech_blocks(self.raw, [o.name for o in self.obs]); self.spoken=[normalize_speech(x) for x in self.lines]
        else:
            obs=[o for o in self.obs if self.mode.get()=="全地点" or o.name in self.selected]
            self.lines=[speech_line(o) for o in obs]; self.spoken=[speech_line(o,True) for o in obs]
        self.text.configure(state="normal"); self.text.delete("1.0","end"); self.text.insert("1.0","\n".join(self.lines)); self.text.configure(state="disabled")
        self.highlight()
    def select_line(self,event):
        if not self.lines:return "break"
        # Tk Text の論理行番号を使用し、画面上の折り返しにも対応する。
        row=int(self.text.index(f"@{event.x},{event.y}").split(".")[0])-1
        self.stop()
        self.index=max(0,min(len(self.lines)-1,row))
        self.rep=0
        self.highlight()
        return "break"
    def highlight(self):
        self.text.tag_remove("current","1.0","end")
        if self.index<len(self.lines):
            n=self.index+1; self.text.tag_add("current",f"{n}.0",f"{n}.end"); self.text.see(f"{n}.0")
        self.status.configure(text=f"{min(self.index+1,len(self.lines))} / {len(self.lines)}  "+("再生中" if self.running else "停止中"))
    def play(self):
        if self.running or not self.lines:return
        if not shutil.which("say"):
            messagebox.showerror("読み上げ","macOS の say が見つかりません。",parent=self.win);return
        try:
            self.r,self.gap,self.times=self.rate.get(),self.pause.get(),self.repeat.get()
            if not (80<=self.r<=300 and 0<=self.gap<=60 and 1<=self.times<=3):raise ValueError()
        except (ValueError,tk.TclError):
            messagebox.showerror("設定","速度80〜300、間隔0〜60、回数1〜3で指定してください。",parent=self.win);return
        if self.index>=len(self.lines):self.index=0
        self.running=True;self.rep=0;self.start_line()
    def start_line(self):
        self.job=None
        if not self.running:return
        if self.index>=len(self.lines):self.stop();return
        self.highlight()
        try:self.proc=subprocess.Popen(["say","-v","Kyoko","-r",str(self.r),self.spoken[self.index]])
        except OSError as e:self.stop();messagebox.showerror("読み上げ",str(e),parent=self.win);return
        self.job=self.win.after(100,self.poll)
    def poll(self):
        self.job=None
        if not self.running:return
        result=self.proc.poll()
        if result is None:self.job=self.win.after(100,self.poll);return
        self.proc=None
        if result!=0:
            self.stop();messagebox.showerror("読み上げ","say が失敗しました。日本語音声 Kyoko が利用可能か確認してください。",parent=self.win);return
        self.rep+=1
        if self.rep>=self.times:self.rep=0;self.index+=1
        if self.index>=len(self.lines):self.stop();return
        self.job=self.win.after(self.gap*1000,self.start_line)
    def stop(self):
        self.running=False
        if self.job is not None:self.win.after_cancel(self.job);self.job=None
        if self.proc is not None:
            if self.proc.poll() is None:self.proc.terminate()
            self.proc=None
        if hasattr(self,"lines"):self.highlight()
    def move(self,delta):
        self.stop();self.index=max(0,min(len(self.lines)-1,self.index+delta));self.highlight()
    def save(self):
        path=filedialog.asksaveasfilename(parent=self.win,defaultextension=".txt",initialfile="kishou_reading.txt",filetypes=[("テキスト","*.txt")])
        if path:
            try:Path(path).write_text(self.label+"\n\n"+"\n".join(self.lines)+"\n",encoding="utf-8")
            except OSError as e:messagebox.showerror("保存",str(e),parent=self.win)
    def close(self):
        self.stop();self.win.destroy()


HISTORICAL_ROOT = Path(__file__).resolve().parent / "historical"

def historical_events():
    path = HISTORICAL_ROOT / "events.json"
    if not path.exists():
        return {}
    events = json.loads(path.read_text(encoding="utf-8"))
    result = {}
    for event in events:
        label = f"{event['date']} {event['time']} JST | {event['title']}"
        if label in result:
            raise ValueError(f"歴史的事例の重複: {label}")
        if event['time'] != '12:00' or event.get('timezone') != 'Asia/Tokyo':
            raise ValueError(f"正午JSTの事例のみ対応: {label}")
        target_date(label)
        result[label] = event
    return result

def historical_path(event, key):
    path = (HISTORICAL_ROOT / event[key]).resolve()
    if not path.is_relative_to(HISTORICAL_ROOT.resolve()) or not path.is_file():
        raise ValueError(f"歴史的資料が見つかりません: {path}")
    return path

def make_historical_answer(observations, selected, label, event):
    selected_obs = [o for o in observations if o.name in selected]
    if not selected_obs:
        raise ValueError("少なくとも1地点を選択してください。")
    fig = make_sheet(observations, selected, label, historical_answer=True)
    fig.suptitle("気象通報 - 観測記号の解答", fontsize=12.5, y=.988)
    figs = [fig]
    if len(selected_obs) > MEMO_SPLIT_THRESHOLD:
        figs.append(make_memo_page(selected_obs, label, True))
    ref = plt.figure(figsize=A4_LANDSCAPE_INCH, dpi=120)
    try:
        img = plt.imread(historical_path(event, "weather_chart"))
        ax = ref.add_axes([.035,.10,.93,.79]); ax.imshow(img); ax.axis("off")
        ref.text(.04,.96,"参考天気図（原図）",fontsize=14,va="top")
        ref.text(.04,.92,label + "  " + event["title"],fontsize=10,va="top")
        ref.text(.04,.065,event.get("chart_source", "出典未登録"),fontsize=8)
        ref.text(.04,.04,event.get("chart_source_url", ""),fontsize=6)
    except Exception:
        for page in figs: plt.close(page)
        plt.close(ref)
        raise
    return [*figs, ref]

class App:
    def __init__(self,root):
        self.root=root
        root.title("気象通報 - 記入用シートメーカー v30.4 歴史的気象現象対応版")
        root.geometry("1560x920")

        setup_japanese_font()

        if not JPWEATHERPLOT_AVAILABLE:
            raise RuntimeError(
                "jpweatherplot の読み込みに失敗しました。\n"
                f"原因: {JPWEATHERPLOT_IMPORT_ERROR}"
            )

        try:
            self.events = historical_events()
        except Exception as exc:
            self.events = {}
            messagebox.showwarning("歴史的事例", str(exc))
        try:
            self.report_options = list(reversed(list_tsuhou_available()))
        except Exception:
            self.report_options = []
        self.report_map = dict(self.report_options)
        self.active_event = None
        initial_text = None
        for first_label, first_url in self.report_options:
            try:
                initial_text = load_tsuhou_text_url(first_url)
                break
            except Exception:
                continue
        if initial_text is None:
            for first_label, event in self.events.items():
                try:
                    initial_text = historical_path(event, "report").read_text(encoding=event.get("encoding", "utf-8"))
                    self.active_event = event
                    break
                except Exception:
                    continue
        if initial_text is None:
            raise RuntimeError("利用可能な気象通報データがありません。")
        self.source_var = tk.StringVar(value="歴史的気象現象" if self.active_event else "最新の気象通報")
        self.raw_report = initial_text
        self.observations = parse_tsuhou_text(initial_text)
        self.isobar_hints = parse_isobar_hints(initial_text)

        self.report_var = tk.StringVar(value=first_label)
        self.date_var = tk.StringVar(value=first_label.split(" | ")[0])

        # 等圧線ヒント（＋と短縮気圧値）の表示切替
        self.show_isobar_hints_var = tk.BooleanVar(value=False)
        self.show_faint_chart_var = tk.BooleanVar(value=False)
        self._hint_chart = None
        self._hint_label = None

        self.vars = {
            o.name: tk.BooleanVar(value=(o.name in RECOMMENDED_20))
            for o in self.observations
        }

        self._build()
        self.preview()

    def open_speech(self):
        SpeechWindow(self)

    def _build(self):
        left=ttk.Frame(self.root,padding=6,width=235)
        left.pack(side=tk.LEFT,fill=tk.Y)
        left.pack_propagate(False)
        right=ttk.Frame(self.root,padding=8)
        right.pack(side=tk.RIGHT,fill=tk.BOTH,expand=True)

        ttk.Label(left,text="気象通報データ").pack(anchor="w")

        source = ttk.Combobox(left, textvariable=self.source_var, values=("最新の気象通報", "歴史的気象現象"), state="readonly")
        source.pack(fill=tk.X)
        source.bind("<<ComboboxSelected>>", self.change_source)
        report_row = ttk.Frame(left)
        report_row.pack(fill=tk.X, pady=(2,4))

        self.report_combo = ttk.Combobox(
            report_row,
            textvariable=self.report_var,
            values=list(self.events) if self.active_event else list(self.report_map),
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

        ttk.Checkbutton(left, text="気圧配置の下書き（薄く表示）",
                        variable=self.show_faint_chart_var,
                        command=self.toggle_faint_chart).pack(anchor="w", pady=(0,7))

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
        ttk.Button(actions,text="解答を表示",command=self.xml_answer).pack(side=tk.LEFT,padx=6)
        ttk.Button(actions,text="問題・解答PDF保存",command=self.save_pair).pack(side=tk.LEFT,padx=6)
        ttk.Button(actions,text="読み上げ",command=self.open_speech).pack(side=tk.LEFT,padx=6)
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

    def change_source(self, event=None):
        labels = list(self.events) if self.source_var.get() == "歴史的気象現象" else list(self.report_map)
        self.report_combo.configure(values=labels)
        self.report_var.set(labels[0] if labels else "")

    def load_selected_report(self):
        label = self.report_var.get()
        event = self.events.get(label) if self.source_var.get() == "歴史的気象現象" else None
        try:
            if event is not None:
                text = historical_path(event, "report").read_text(encoding=event.get("encoding", "utf-8"))
            else:
                url = self.report_map.get(label)
                if not url: raise ValueError("選択可能な気象通報がありません。")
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

        self.active_event = event
        self._hint_chart = self._hint_label = None
        if event is not None: self.show_faint_chart_var.set(False)
        self.raw_report = text
        self.observations = observations
        self.isobar_hints = isobar_hints
        self.date_var.set(label.split(" | ")[0])

        self.vars = {
            o.name: tk.BooleanVar(
                value=(o.name in old_selected)
            )
            for o in self.observations
        }

        self._build_station_checkboxes()
        self.toggle_faint_chart()

    def recommended(self):
        for o in self.observations:
            self.vars[o.name].set(o.name in RECOMMENDED_20)

    def all_on(self):
        for v in self.vars.values(): v.set(True)

    def all_off(self):
        for v in self.vars.values(): v.set(False)

    def toggle_faint_chart(self):
        if self.active_event is not None and self.show_faint_chart_var.get():
            self.show_faint_chart_var.set(False)
            messagebox.showinfo("下書き", "歴史的事例の画像は地図に重ねられません。等圧線ヒントを利用してください。")
        if self.show_faint_chart_var.get():
            label = self.date_var.get()
            if self._hint_label != label or self._hint_chart is None:
                try:
                    chart = self.resolve_chart(label)
                    if chart is None:
                        self.show_faint_chart_var.set(False)
                    else:
                        self._hint_chart, self._hint_label = chart, label
                except Exception as exc:
                    self.show_faint_chart_var.set(False)
                    messagebox.showerror("下書き取得エラー", str(exc))
        self.preview()

    def active_hint_chart(self):
        if self.show_faint_chart_var.get() and self._hint_label == self.date_var.get():
            return self._hint_chart
        return None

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
        if len(selected)>MEMO_SPLIT_THRESHOLD:
            self.memo_ax.axis("off")
            self.memo_ax.text(.05,.9,"メモ欄は別紙に出力",fontsize=10,va="top")
            self.memo_ax.text(.05,.8,f"{len(selected)}地点 / 2列",fontsize=9)
        else: draw_memo_table(self.memo_ax,selected,self.date_var.get())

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

        hint_chart = self.active_hint_chart()
        if hint_chart is not None:
            draw_faint_chart(self.map_fg_ax, hint_chart, self.observations)

        renderer=self.canvas_plot.get_renderer()
        self.memo_ax.draw(renderer)
        self.map_fg_ax.draw(renderer)

        # TkAgg の blit で必要部分を画面へ反映
        self.canvas_plot.blit(self.fig.bbox)

    def resolve_chart(self, label):
        try:
            return get_chart(label)
        except Exception as exc:
            if not messagebox.askyesno("XML取得", f"自動取得できませんでした。\n{exc}\nローカルのVZSA50を選択しますか？"):
                return None
            source = filedialog.askopenfilename(filetypes=[("VZSA50 XML", "*.xml")])
            if not source: return None
            data = Path(source).read_bytes()
            if "VZSA50" not in Path(source).name:
                raise ValueError("VZSA50のXMLファイルを選択してください。")
            if chart_time(data) != target_date(label):
                raise ValueError("気象通報とXMLの実況日時が一致しません。")
            chart = load_chart(source)
            CACHE.mkdir(exist_ok=True)
            path = CACHE / target_date(label).strftime("VZSA50_%Y%m%d_%H%M.xml")
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
            return chart

    def save_pair(self):
        from matplotlib.backends.backend_pdf import PdfPages
        sel = self.selected_names()
        if not sel:
            messagebox.showwarning("確認", "少なくとも1地点を選択してください。")
            return
        figs = []
        try:
            label = self.date_var.get()
            chart = None if self.active_event else self.resolve_chart(label)
            if chart is None and not self.active_event: return
            path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")], initialfile=target_date(label).strftime("kishou_pair_%Y%m%d.pdf"))
            if not path: return
            obs = list(self.observations)
            figs.append(make_sheet(obs, sel, label, isobar_hints=self.isobar_hints if self.show_isobar_hints_var.get() else [], hint_chart=chart if self.show_faint_chart_var.get() else None))
            selected=[o for o in obs if o.name in sel]
            if len(selected)>MEMO_SPLIT_THRESHOLD: figs.append(make_memo_page(selected,label))
            if self.active_event:
                figs.extend(make_historical_answer(obs, sel, label, self.active_event))
            else:
                figs.append(make_sheet(obs, sel, label, chart=chart))
                if len(selected)>MEMO_SPLIT_THRESHOLD: figs.append(make_memo_page(selected,label,True))
            dest = Path(path)
            tmp = dest.with_name(dest.name + ".tmp")
            try:
                with PdfPages(tmp) as pdf:
                    for fig in figs: pdf.savefig(fig, facecolor="white")
                tmp.replace(dest)
            finally:
                if tmp.exists(): tmp.unlink()
            messagebox.showinfo("保存完了", f"{len(figs)}ページ（問題→解答、別紙メモ欄を含む場合あり）\n{path}")
        except Exception as exc:
            messagebox.showerror("保存エラー", str(exc))
        finally:
            for fig in figs: plt.close(fig)

    def historical_answer(self):
        from matplotlib.backends.backend_pdf import PdfPages
        label = self.date_var.get()
        figs = make_historical_answer(self.observations, self.selected_names(), label, self.active_event)
        win = tk.Toplevel(self.root)
        win.title("歴史的気象現象 — 解答・参考天気図")
        win.geometry("1150x820")
        bar = ttk.Frame(win); bar.pack(fill="x")
        notebook = ttk.Notebook(win); notebook.pack(fill="both", expand=True)
        def save():
            path = filedialog.asksaveasfilename(parent=win, defaultextension=".pdf", filetypes=[("PDF","*.pdf")], initialfile=target_date(label).strftime("kishou_answer_%Y%m%d.pdf"))
            if path:
                try:
                    with PdfPages(path) as pdf:
                        for fig in figs: pdf.savefig(fig, facecolor="white")
                except Exception as exc: messagebox.showerror("保存エラー", str(exc), parent=win)
        ttk.Button(bar,text="解答PDF保存",command=save).pack(side="left")
        titles = ("観測記号・メモ欄", "参考天気図") if len(figs) == 2 else ("観測記号", "メモ欄解答", "参考天気図")
        for title, fig in zip(titles, figs):
            frame=ttk.Frame(notebook); notebook.add(frame,text=title)
            canvas=FigureCanvasTkAgg(fig,master=frame)
            canvas.get_tk_widget().pack(fill="both",expand=True); canvas.draw()
        def close():
            for fig in figs: plt.close(fig)
            win.destroy()
        win.protocol("WM_DELETE_WINDOW",close)
        notebook.select(len(figs) - 1)

    def xml_answer(self):
        if self.active_event:
            try: self.historical_answer()
            except Exception as exc: messagebox.showerror("参考解答", str(exc))
            return
        try:
            label=self.date_var.get()
            chart=self.resolve_chart(label)
            if chart is None: return
            selected = self.selected_names()
            observations = list(self.observations)
            fig=make_sheet(observations,selected,label,chart=chart)
            win=tk.Toplevel(self.root)
            win.title("教師用模範解答（VZSA50）")
            win.geometry("1150x820")
            def save():
                path=filedialog.asksaveasfilename(parent=win,defaultextension=".pdf",filetypes=[("PDF","*.pdf")],initialfile=target_date(label).strftime("kishou_answer_%Y%m%d.pdf"))
                if path:
                    try: save_sheet_pages(path,fig,[o for o in observations if o.name in selected],label,True)
                    except Exception as e: messagebox.showerror("保存エラー",str(e),parent=win)
            ttk.Button(win,text="解答PDF保存",command=save).pack(anchor="w")
            canvas=FigureCanvasTkAgg(fig,master=win)
            canvas.get_tk_widget().pack(fill=tk.BOTH,expand=True)
            canvas.draw()
            def reverse_fronts():
                nonlocal fig, canvas
                new_fig = make_sheet(observations, selected, label, chart=chart, flip_fronts=flip_var.get())
                canvas.get_tk_widget().destroy()
                plt.close(fig)
                fig = new_fig
                canvas = FigureCanvasTkAgg(fig, master=win)
                canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
                canvas.draw()
            flip_var = tk.BooleanVar(master=win, value=False)
            ttk.Checkbutton(win, text="前線記号の向きを反転（原図照合用）", variable=flip_var, command=reverse_fronts).pack(anchor="w", before=canvas.get_tk_widget())
            def close():
                plt.close(fig)
                win.destroy()
            win.protocol("WM_DELETE_WINDOW",close)
        except Exception as e:
            messagebox.showerror("XML解答の作成エラー",str(e))

    def save_pdf(self):
        sel=self.selected_names()
        if not sel:
            messagebox.showwarning("確認","少なくとも1地点は生徒記入地点にしてください。")
            return
        path=filedialog.asksaveasfilename(
            title="PDFを保存",
            defaultextension=".pdf",
            filetypes=[("PDF","*.pdf")],
            initialfile="kishou_tsuhou_sheet_v30_1.pdf"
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
                hint_chart=self.active_hint_chart(),
            )
            save_sheet_pages(path,fig,[o for o in self.observations if o.name in sel],self.date_var.get())
            plt.close(fig)
            messagebox.showinfo("保存完了",f"保存しました\n{path}")
        except Exception as e:
            messagebox.showerror("エラー",str(e))


def save_sheet_pages(path, fig, selected, label, answer=False):
    from matplotlib.backends.backend_pdf import PdfPages
    with PdfPages(path) as pdf:
        pdf.savefig(fig,facecolor="white")
        if len(selected)>MEMO_SPLIT_THRESHOLD:
            memo=make_memo_page(selected,label,answer)
            try: pdf.savefig(memo,facecolor="white")
            finally: plt.close(memo)


def main():
    root=tk.Tk()
    App(root)
    root.mainloop()

if __name__=="__main__":
    main()
