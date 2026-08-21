#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
気象通報教材 - 記入用シートメーカー v1.3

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
    Observation,
    get_station,
    load_tsuhou,
    load_tsuhou_url,
    list_tsuhou_available,
)
    JPWEATHERPLOT_AVAILABLE = True
except Exception:
    add_station_model_geo = None
    add_blank_station_circle = None
    JPWEATHERPLOT_AVAILABLE = False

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

# ============================================================
# 2. 表示設定
# ============================================================

MAP_CRS = ccrs.PlateCarree()
MAP_EXTENT = [122.0, 147.5, 23.0, 46.5]
A4_LANDSCAPE_INCH = (11.69, 8.27)

# 観測点記号の共通サイズ。
# 空欄地点も印刷済み地点も「同じ円」を使う。
# 半径8 pt → 直径16 pt（印刷時 約5.6 mm）。
STATION_SYMBOL_RADIUS_PT = 3.8
STATION_SYMBOL_LINE_WIDTH = 0.80

# 記号全体も円サイズに合わせて少し大きめにする。
STATION_SHAFT_LENGTH_PT = 17.0
STATION_FEATHER_LENGTH_PT = 3.6
STATION_FIRST_FEATHER_LENGTH_PT = 5.2
STATION_FEATHER_SPACING_PT = 2.2
STATION_VALUE_FONTSIZE = 7.0
STATION_MODIFIER_FONTSIZE = 7.0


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
        xycoords=MAP_CRS._as_mpl_transform(ax),
        xytext=(5, -5),
        textcoords="offset points",
        fontsize=4.5,
        color="0.25",
        ha="left",
        va="top",
        zorder=10,
    )


def draw_prefilled_station(ax, obs):
    """未選択地点: jpweatherplot で観測記号一式を印刷する。"""
    ensure_jpweatherplot()

    # 風向・風力が欠測の地点は、観測点の円だけを表示する。
    # （気象通報側で「不明」のため、架空の風向記号は描かない）
    if obs.wind_direction is None or obs.wind_force is None:
        x, y = ax.projection.transform_point(
            obs.lon,
            obs.lat,
            MAP_CRS,
        )
        add_blank_station_circle(
            ax,
            x,
            y,
            radius=STATION_SYMBOL_RADIUS_PT,
            line_width=STATION_SYMBOL_LINE_WIDTH,
            zorder=9,
        )
        draw_station_name(ax, obs)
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
        source_crs=MAP_CRS,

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
        temp_offset_pt=(-15.0, 11.0),
        pressure_offset_pt=(18.0, 11.0),
    )

    draw_station_name(ax, obs)


def draw_blank_station(ax, obs):
    """
    選択地点: 生徒記入用の空の観測点○。

    印刷済み地点と同じ円サイズ・線幅で描く。
    """
    ensure_jpweatherplot()

    # 経度・緯度 → 現在のCartopy地図座標へ変換
    x, y = ax.projection.transform_point(
        obs.lon,
        obs.lat,
        MAP_CRS,
    )

    add_blank_station_circle(
        ax,
        x,
        y,
        radius=STATION_SYMBOL_RADIUS_PT,
        line_width=STATION_SYMBOL_LINE_WIDTH,
        zorder=9,
    )

    draw_station_name(ax, obs)


# ============================================================
# 4. シート
# ============================================================

def draw_map(ax, observations, selected_names):
    ax.set_extent(MAP_EXTENT, crs=MAP_CRS)

    ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="white", zorder=0)
    ax.add_feature(cfeature.OCEAN.with_scale("50m"), facecolor="white", zorder=0)
    ax.add_feature(cfeature.COASTLINE.with_scale("50m"),
                   linewidth=0.7, edgecolor="0.20", zorder=2)
    ax.add_feature(cfeature.BORDERS.with_scale("50m"),
                   linewidth=0.3, edgecolor="0.60", linestyle=":", zorder=2)

    gl = ax.gridlines(
        crs=MAP_CRS,
        draw_labels=True,
        x_inline=False,
        y_inline=False,
        linewidth=0.3,
        color="0.76",
        linestyle="-",
        alpha=0.9,
        xlocs=np.arange(120,151,5),
        ylocs=np.arange(20,51,5),
    )
    gl.top_labels=False
    gl.right_labels=False
    gl.xlabel_style={"size":6.5}
    gl.ylabel_style={"size":6.5}

    # 先に「印刷済み地点」、その後に「生徒記入地点」
    for obs in observations:
        if obs.name not in selected_names:
            draw_prefilled_station(ax, obs)

    for obs in observations:
        if obs.name in selected_names:
            draw_blank_station(ax, obs)

    ax.set_title("天気図記入欄", fontsize=11, pad=7)


def draw_memo_table(ax, selected, date_text):
    ax.axis("off")
    ax.set_xlim(0,1); ax.set_ylim(0,1)

    ax.text(0.02,0.975,"気象通報メモ欄",fontsize=12,weight="bold",va="top")
    ax.text(0.02,0.94,date_text,fontsize=9,va="top")
    ax.text(0.02,0.908,
            "チェックした地点だけを聞き取り、右の空欄地点へ記入する。",
            fontsize=7.2,va="top")

    cols=[("地点",0.02,0.21),("風向・風力",0.21,0.46),
          ("天気",0.46,0.61),("気圧",0.61,0.78),("気温",0.78,0.94)]

    y_top=0.865
    row_h=min(0.0315,0.62/max(len(selected),1))
    y_bottom=y_top-row_h*(len(selected)+1)

    ax.plot([.02,.94,.94,.02,.02],
            [y_top,y_top,y_bottom,y_bottom,y_top],
            color=".25",lw=.7)

    for x in [.21,.46,.61,.78]:
        ax.plot([x,x],[y_top,y_bottom],color=".55",lw=.4)

    for i in range(len(selected)+1):
        y=y_top-row_h*(i+1)
        ax.plot([.02,.94],[y,y],color=".67",lw=.35)

    for label,x0,x1 in cols:
        ax.text((x0+x1)/2,y_top-row_h/2,label,
                fontsize=6.6,ha="center",va="center",weight="bold")

    for i,obs in enumerate(selected):
        y=y_top-row_h*(i+1.5)
        ax.text(.03,y,obs.name,fontsize=6.6,va="center")

    memo_top=y_bottom-.035
    ax.text(.02,memo_top,"高・低気圧、台風、前線、等圧線など",
            fontsize=7.3,weight="bold",va="top")
    box_top=memo_top-.026
    box_bottom=.045
    ax.plot([.02,.94,.94,.02,.02],
            [box_top,box_top,box_bottom,box_bottom,box_top],
            color=".45",lw=.55)
    for frac in (.25,.5,.75):
        y=box_bottom+(box_top-box_bottom)*frac
        ax.plot([.035,.925],[y,y],color=".82",lw=.35,linestyle="--")


def make_sheet(observations, selected_names, date_text):
    selected=[o for o in observations if o.name in selected_names]

    fig=plt.figure(figsize=A4_LANDSCAPE_INCH,dpi=120)
    gs=fig.add_gridspec(
        1,2,width_ratios=[0.36,0.64],
        left=.025,right=.985,top=.955,bottom=.045,wspace=.04
    )
    memo_ax=fig.add_subplot(gs[0,0])
    map_ax=fig.add_subplot(gs[0,1],projection=MAP_CRS)

    draw_memo_table(memo_ax,selected,date_text)
    draw_map(map_ax,observations,selected_names)

    fig.suptitle("気象通報 - 天気図作成シート",fontsize=12.5,y=.988)
    return fig


# ============================================================
# 5. GUI
# ============================================================

class App:
    def __init__(self,root):
        self.root=root
        root.title("気象通報 - 記入用シートメーカー v1.3")
        root.geometry("1200x820")

        setup_japanese_font()

        if not JPWEATHERPLOT_AVAILABLE:
            messagebox.showwarning(
                "jpweatherplot が見つかりません",
                "観測記号の描画には jpweatherplot が必要です。\n"
                "GitHub版をインストールしてから再起動してください。"
            )

        self.report_options = list_tsuhou_available()
        if not self.report_options:
            raise RuntimeError("気象庁の気象通報データ一覧を取得できませんでした。")

        # 新しい日付を先頭に並べる
        self.report_options = list(reversed(self.report_options))
        self.report_map = {label: url for label, url in self.report_options}

        first_label, first_url = self.report_options[0]
        self.observations = load_tsuhou_url(first_url)

        self.report_var = tk.StringVar(value=first_label)
        self.date_var = tk.StringVar(value=first_label)

        self.vars = {
            o.name: tk.BooleanVar(value=(o.name in RECOMMENDED_20))
            for o in self.observations
        }

        self._build()
        self.preview()

    def _build(self):
        left=ttk.Frame(self.root,padding=8)
        left.pack(side=tk.LEFT,fill=tk.Y)
        right=ttk.Frame(self.root,padding=8)
        right.pack(side=tk.RIGHT,fill=tk.BOTH,expand=True)

        ttk.Label(left,text="気象通報データ").pack(anchor="w")

        report_row = ttk.Frame(left)
        report_row.pack(fill=tk.X, pady=(2,8))

        self.report_combo = ttk.Combobox(
            report_row,
            textvariable=self.report_var,
            values=[label for label, _ in self.report_options],
            state="readonly",
            width=22,
        )
        self.report_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Button(
            report_row,
            text="読込",
            command=self.load_selected_report,
        ).pack(side=tk.LEFT, padx=(5,0))

        buttons=ttk.Frame(left); buttons.pack(fill=tk.X,pady=(0,8))
        ttk.Button(buttons,text="おすすめ20",command=self.recommended).pack(side=tk.LEFT,padx=(0,3))
        ttk.Button(buttons,text="全選択",command=self.all_on).pack(side=tk.LEFT,padx=3)
        ttk.Button(buttons,text="全解除",command=self.all_off).pack(side=tk.LEFT,padx=3)

        self.count=ttk.Label(left,text="")
        self.count.pack(anchor="w",pady=(0,6))

        ttk.Label(
            left,
            text="☑ = 生徒が自分で記入\n□ = 観測記号を印刷済み",
            foreground="#333"
        ).pack(anchor="w",pady=(0,6))

        canvas=tk.Canvas(left,width=310,height=600)
        sb=ttk.Scrollbar(left,orient="vertical",command=canvas.yview)
        self.station_frame=ttk.Frame(canvas)
        self.station_frame.bind(
            "<Configure>",
            lambda e:canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0,0),window=self.station_frame,anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side=tk.LEFT,fill=tk.Y)
        sb.pack(side=tk.RIGHT,fill=tk.Y)

        self._build_station_checkboxes()

        actions=ttk.Frame(right)
        actions.pack(fill=tk.X,pady=(0,5))
        ttk.Button(actions,text="プレビュー更新",command=self.preview).pack(side=tk.LEFT,padx=(0,6))
        ttk.Button(actions,text="PDF保存",command=self.save_pdf).pack(side=tk.LEFT,padx=6)
        status = []
        status.append("jpweatherplot: OK" if JPWEATHERPLOT_AVAILABLE else "jpweatherplot: 未導入")
        status.append("MetPy: OK" if METPY_AVAILABLE else "MetPy: 未使用")
        ttk.Label(actions, text=" / ".join(status)).pack(side=tk.RIGHT)

        self.fig=Figure(figsize=(9,6.3),dpi=100)
        self.canvas_plot=FigureCanvasTkAgg(self.fig,master=right)
        self.canvas_plot.get_tk_widget().pack(fill=tk.BOTH,expand=True)

    def selected_names(self):
        return {n for n,v in self.vars.items() if v.get()}


    def _build_station_checkboxes(self):
        for child in self.station_frame.winfo_children():
            child.destroy()

        regions = []
        for o in self.observations:
            if o.station.region not in regions:
                regions.append(o.station.region)

        for region in regions:
            box = ttk.LabelFrame(self.station_frame, text=region, padding=5)
            box.pack(fill=tk.X, pady=3)

            for o in [x for x in self.observations if x.station.region == region]:
                ttk.Checkbutton(
                    box,
                    text=o.name,
                    variable=self.vars[o.name],
                    command=self.preview,
                ).pack(anchor="w")

    def load_selected_report(self):
        label = self.report_var.get()
        url = self.report_map.get(label)

        if not url:
            messagebox.showerror("エラー", "選択した気象通報データのURLが見つかりません。")
            return

        try:
            observations = load_tsuhou_url(url)
        except Exception as e:
            messagebox.showerror("読込エラー", str(e))
            return

        if not observations:
            messagebox.showerror("読込エラー", "観測データを取得できませんでした。")
            return

        # 現在のチェック状態をできるだけ引き継ぐ
        old_selected = self.selected_names()

        self.observations = observations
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
        self.preview()

    def all_on(self):
        for v in self.vars.values(): v.set(True)
        self.preview()

    def all_off(self):
        for v in self.vars.values(): v.set(False)
        self.preview()

    def preview(self):
        sel=self.selected_names()
        self.count.config(text=f"生徒が記入: {len(sel)}地点 / 印刷済み: {len(self.observations)-len(sel)}地点")

        self.fig.clear()
        selected=[o for o in self.observations if o.name in sel]
        gs=self.fig.add_gridspec(
            1,2,width_ratios=[.36,.64],
            left=.03,right=.98,top=.93,bottom=.05,wspace=.05
        )
        memo=self.fig.add_subplot(gs[0,0])
        mapax=self.fig.add_subplot(gs[0,1],projection=MAP_CRS)
        draw_memo_table(memo,selected,self.date_var.get())
        draw_map(mapax,self.observations,sel)
        self.fig.suptitle("気象通報 - 天気図作成シート",fontsize=11)
        self.canvas_plot.draw_idle()

    def save_pdf(self):
        sel=self.selected_names()
        if not sel:
            messagebox.showwarning("確認","少なくとも1地点は生徒記入地点にしてください。")
            return
        path=filedialog.asksaveasfilename(
            title="PDFを保存",
            defaultextension=".pdf",
            filetypes=[("PDF","*.pdf")],
            initialfile="kishou_tsuhou_sheet_v13.pdf"
        )
        if not path: return
        try:
            fig=make_sheet(self.observations,sel,self.date_var.get())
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
