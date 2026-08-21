# 気象通報シートメーカー (Kishou Sheet Maker)

気象庁が公開している「漁業気象通報」のデータを利用して、
中学校理科・気象分野の学習用天気図シートを作成するPythonアプリです。

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 主な機能

- 気象庁Webサイトから最新の気象通報を取得
- 過去約1週間分の気象通報から選択
- 生徒が記入する観測地点を自由に選択
- それ以外の地点は観測記号を自動印刷
- A4横向きPDFとして保存
- 気象通報聞き取り用メモ欄を自動作成

---

## スクリーンショット

（後で追加）

---

## 必要環境

- Python 3.10以上
- jpweatherplot
- matplotlib
- cartopy
- numpy

---

## インストール

```bash
git clone https://github.com/taku284730/kishou-sheet-maker.git
cd kishou-sheet-maker

pip install -e .
```

---

## 起動

```bash
python kishou_sheet_maker.py
```

---

## 使い方

1. 気象通報の日付を選択
2. 生徒が記入する地点をチェック
3. 「PDF保存」を押す

以上です。

---

## 使用ライブラリ

このアプリは

**jpweatherplot**

を利用しています。

https://github.com/taku284730/jpweatherplot

---

## ライセンス

MIT License