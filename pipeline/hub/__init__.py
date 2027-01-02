# -*- coding: utf-8 -*-
"""競技をまたぐページ（試合結果・競技・大学・記録・大学選び・マイチーム・トップ）。"""
from . import curiosity, highlight, journey, pages, records, store, teikisen, universities, versus, week


def build_all(gs, stats):
    """競技ごとのページを作ったあとに呼ぶ。返り値はトップページが使うデータ。"""
    data = store.load(gs, stats)
    pages.build_results(data)
    pages.build_sports(data)
    universities.build(data)
    data.teikisen = teikisen.load()
    versus.build(data)
    teikisen.build(data)
    versus.inject(data)
    if versus.STYLE not in gs.STYLE:     # style.css はこのあと gs.STYLE から書き出される
        gs.STYLE += versus.STYLE
    week.build(data)
    if week.STYLE not in gs.STYLE:
        gs.STYLE += week.STYLE
    journey.inject(data)
    if journey.STYLE not in gs.STYLE:
        gs.STYLE += journey.STYLE + highlight.STYLE
    records.build(data)
    data.curiosity_picks = records.highlights(data, 3)
    curiosity.build(data)
    gs.STYLE += curiosity.STYLE
    pages.build_find(data)
    pages.build_my_team(data)
    return data
