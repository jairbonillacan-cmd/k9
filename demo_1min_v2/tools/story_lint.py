#!/usr/bin/env python3
"""story_lint.py — Linter de calidad narrativa para guiones de Kiro Blox.

Implementa las métricas duras de `.agents/rules/guion-historias.md` (§4).

Uso:
    python3 demo_1min_v2/tools/story_lint.py <script.json> [--format short|short_estilo3|long]
        [--payoff gomita --payoff "cristal rojo"] [--target-seconds 55] [--json]

Acepta guiones como lista de bloques o como {"meta": {...}, "blocks": [...]}.
Si existe `alignment.json` (faster-whisper) junto al guion, usa los tiempos
reales; si no, estima los tiempos a 2.75 palabras/s + `pause_after`.

Código de salida: 0 = PASS (o solo WARN), 1 = FAIL.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

WORDS_PER_SEC = 3.35  # ~201 ppm, ritmo editorial ágil V8.5 para Shorts (190-220 ppm)

TAG_RE = re.compile(r"<[^>]+>")
WORD_RE = re.compile(r"[\wáéíóúüñÁÉÍÓÚÜÑ]+", re.UNICODE)
SENT_SPLIT_RE = re.compile(r"[.!?…]+")
NUM_WORDS = {
    "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez",
    "once", "doce", "trece", "catorce", "quince", "dieciséis", "veinte", "veinticuatro",
    "veintisiete", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta",
    "noventa", "cien", "ciento", "doscientos", "trescientos", "cuatrocientos",
    "quinientos", "mil", "millón", "millones", "gramos", "gramo", "kilos", "kilo",
    "metros", "metro", "segundos", "minutos",
}
FORESHADOW_RE = re.compile(
    r"(ni yo sab[ií]a|todav[ií]a no sab[ií]a|sin saber que|antes de que veas|"
    r"lo que no sab[ií]a|eso me salvar[ií]a|eso cambiar[ií]a todo|"
    r"tenemos que regresar)",
    re.IGNORECASE,
)

LIMITS = {
    "short": dict(wpm=(175, 225), vo_max=55.0, long_sent_pct=0.0, num_pct=3.0,
                  hook_words=25, gag_gap=12.0, min_lines_recurrent=0,
                  min_direct_dialogue=0),
    "short_estilo3": dict(wpm=(185, 235), vo_max=92.0, long_sent_pct=3.0, num_pct=4.5,
                          hook_words=28, gag_gap=20.0, min_lines_recurrent=0,
                          min_direct_dialogue=2),
    "long": dict(wpm=(145, 190), vo_max=45.0, long_sent_pct=3.0, num_pct=1.5,
                 hook_words=45, gag_gap=45.0, min_lines_recurrent=4,
                 min_direct_dialogue=0),
}
RECURRENT = {"kiro", "mia", "sora", "beto", "tomi", "nube", "dante", "vex", "rocco"}
RECURRENT_SECONDARY = {"mia", "sora", "beto", "tomi", "nube", "dante", "vex", "rocco"}
PAUSE_TAG_RE = re.compile(r"<\s*(?:short|long)\s+pause\s*>", re.IGNORECASE)


def _block_text(b: dict) -> str:
    return str(b.get("tts_text") or b.get("clean_text") or b.get("text") or "")


def load_script(path: Path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    meta = {}
    if isinstance(data, dict):
        top_meta = {k: v for k, v in data.items() if k not in ("blocks", "lines", "meta")}
        meta = {**top_meta, **(data.get("meta") or {})}
        blocks = data.get("blocks") or data.get("lines") or []
    else:
        blocks = data
    return meta, blocks


def words(text: str):
    return WORD_RE.findall(TAG_RE.sub(" ", text))


def load_alignment(script_path: Path):
    for cand in (script_path.parent / "alignment.json", script_path.parent / "audio" / "alignment.json"):
        if cand.exists():
            try:
                al = json.loads(cand.read_text(encoding="utf-8-sig"))
                out = {}
                items = al if isinstance(al, list) else al.get("blocks", al.get("lines", []))
                for it in items:
                    if isinstance(it, dict) and "id" in it and "start" in it:
                        out[it["id"]] = (float(it["start"]), float(it.get("end", it["start"])))
                if out:
                    return out
            except Exception:
                pass
    return None


def lint(path: Path, fmt: str | None, payoffs_cli: list[str], target_s: float | None):
    meta, blocks = load_script(path)
    texts = [_block_text(b) for b in blocks]
    wcounts = [len(words(t)) for t in texts]
    total_words = sum(wcounts)
    if not fmt:
        if meta.get("format") == "short_estilo3" or meta.get("style") == "estilo3":
            fmt = "short_estilo3"
        else:
            fmt = meta.get("format") or ("short" if total_words < 450 else "long")
    L = LIMITS[fmt]
    results = []  # (level, name, detail)

    def add(level, name, detail):
        results.append((level, name, detail))

    # --- Tiempos ---
    align = load_alignment(path)
    times, t = [], 0.0
    for b, n in zip(blocks, wcounts):
        if align and b.get("id") in align:
            s, e = align[b["id"]]
            times.append((s, e))
            t = e
        else:
            s = t
            e = s + n / WORDS_PER_SEC
            times.append((s, e))
            t = e + float(b.get("pause_after") or 0.0)
    est_dur = times[-1][1] if times else 0.0
    target_s = target_s or meta.get("target_seconds")
    ref_s, ref_lbl = (est_dur, "duración real alineada") if align else (target_s, "objetivo")
    if ref_s:
        wpm = total_words / (float(ref_s) / 60.0)
        lo, hi = L["wpm"]
        add("PASS" if lo <= wpm <= hi else "WARN", "ppm",
            f"{wpm:.0f} ppm sobre {float(ref_s):.0f} s de {ref_lbl} (rango {lo}-{hi})")
    if target_s and not align:
        add("PASS" if est_dur <= float(target_s) * 1.05 else "WARN", "cabe_en_duracion",
            f"~{est_dur:.0f} s estimados a {WORDS_PER_SEC*60:.0f} ppm vs {float(target_s):.0f} s objetivo")
    add("INFO", "duracion", f"{total_words} palabras, ~{est_dur/60:.1f} min "
        f"({'alineación real' if align else 'estimada'})")

    # --- Voz en off ---
    vo = sum(n for b, n in zip(blocks, wcounts)
             if b.get("speaker", "").lower() == "kiro" and not b.get("direct_dialogue"))
    vo_pct = 100 * vo / max(total_words, 1)
    add("PASS" if vo_pct <= L["vo_max"] else "FAIL", "voz_en_off",
        f"{vo_pct:.1f} % (máx {L['vo_max']:.0f} %)")
    if L.get("min_direct_dialogue", 0) > 0:
        dd_count = sum(1 for b in blocks if b.get("direct_dialogue") is True)
        add("PASS" if dd_count >= L["min_direct_dialogue"] else "FAIL", "micro_dialogos",
            f"{dd_count} bloques con direct_dialogue=True (mín {L['min_direct_dialogue']})")

    # --- Oraciones largas ---
    sents = []
    for b, txt in zip(blocks, texts):
        for s in SENT_SPLIT_RE.split(TAG_RE.sub(" ", txt)):
            n = len(words(s))
            if n:
                sents.append((n, b.get("id", "?"), s.strip()))
    long_s = [s for s in sents if s[0] > 18]
    pct = 100 * len(long_s) / max(len(sents), 1)
    lvl = "PASS" if pct <= L["long_sent_pct"] else "FAIL"
    worst = ", ".join(f"{i}({n})" for n, i, _ in sorted(long_s, reverse=True)[:5])
    add(lvl, "oraciones_largas", f"{len(long_s)}/{len(sents)} > 18 palabras ({pct:.1f} %)"
        + (f" — peores: {worst}" if long_s else ""))

    # --- Densidad numérica ---
    nums = sum(1 for txt in texts for w in words(txt) if w.lower() in NUM_WORDS or w.isdigit())
    npct = 100 * nums / max(total_words, 1)
    add("PASS" if npct <= L["num_pct"] else "FAIL", "densidad_numerica",
        f"{nums} palabras numéricas/unidades ({npct:.1f} %, máx {L['num_pct']} %) — mover al HUD")

    # --- Gancho ---
    hw = wcounts[0] if wcounts else 0
    add("PASS" if hw <= L["hook_words"] else "WARN", "gancho",
        f"bloque 1 = {hw} palabras (máx {L['hook_words']})")
    if fmt in ("short", "short_estilo3") and texts:
        has_hook_pause = bool(PAUSE_TAG_RE.search(texts[0]))
        add("FAIL" if has_hook_pause else "PASS", "gancho_sin_pausa",
            "bloque 1 contiene <short/long pause> (prohibido en 0:00–0:03)" if has_hook_pause
            else "arranque limpio sin pausas muertas en 0:00–0:03")

    # --- Frases de anticipación ---
    fs = [(b.get("id"), m.group(0)) for b, txt in zip(blocks, texts) for m in FORESHADOW_RE.finditer(txt)]
    add("PASS" if not fs else "FAIL", "anticipacion",
        "ninguna" if not fs else "; ".join(f"{i}: '{p}'" for i, p in fs))

    # --- Spoiler del pago ---
    payoffs = {k: v for k, v in (meta.get("payoffs") or {}).items()}
    for p in payoffs_cli:
        payoffs[p] = [p]
    if payoffs:
        n_hook = max(1, round(len(blocks) * (0.03 if fmt == "long" else 0.06)))
        for pid, kws in payoffs.items():
            kws = [k.lower() for k in (kws if isinstance(kws, list) else [kws])]
            setup_idx = next((i for i, b in enumerate(blocks) if b.get("setup_of") == pid), None)
            payoff_idx = next((i for i, b in enumerate(blocks) if b.get("payoff_of") == pid), None)
            mentions = [i for i, txt in enumerate(texts) if any(k in txt.lower() for k in kws)]
            spoil = [i for i in mentions if i < n_hook]
            if setup_idx is not None:
                spoil += [i for i in mentions if i < setup_idx]
            spoil = sorted(set(spoil))
            if spoil:
                add("FAIL", f"spoiler:{pid}", "mencionado antes de su siembra/en el gancho: "
                    + ", ".join(blocks[i].get("id", str(i)) for i in spoil))
            else:
                add("PASS", f"spoiler:{pid}", f"{len(mentions)} menciones, sin spoiler")
            if payoff_idx is None and setup_idx is None:
                add("WARN", f"siembra:{pid}", "sin campos setup_of/payoff_of para verificar la tabla")
    else:
        add("WARN", "spoiler", "sin payoffs declarados (meta.payoffs o --payoff)")

    # --- Separación de gags ---
    gag_t = [times[i][0] for i, b in enumerate(blocks)
             if b.get("gag") or b.get("runner") or "<laugh>" in texts[i]]
    if gag_t:
        pts = [0.0] + gag_t + [est_dur]
        gap = max(b - a for a, b in zip(pts, pts[1:]))
        add("PASS" if gap <= L["gag_gap"] else "WARN", "ritmo_humor",
            f"{len(gag_t)} bloques con gag; hueco máximo {gap:.0f} s (máx {L['gag_gap']:.0f} s)")
    else:
        add("WARN", "ritmo_humor", "ningún bloque marcado con gag/runner/<laugh>")

    # --- Balance de reparto y rotación Estilo 3 ---
    lines = {}
    for b in blocks:
        sp = b.get("speaker", "?").lower()
        lines[sp] = lines.get(sp, 0) + 1
    if fmt == "short_estilo3" and not meta.get("allow_recurrent_cast"):
        cast_raw = meta.get("cast")
        cast_keys = set()
        if isinstance(cast_raw, dict):
            cast_keys = {str(k).lower() for k in cast_raw.keys()}
        elif isinstance(cast_raw, list):
            cast_keys = {str(c.get("id", c.get("name", ""))).lower() for c in cast_raw if isinstance(c, dict)}
        found_rec = sorted((set(lines.keys()) | cast_keys) & RECURRENT_SECONDARY)
        add("FAIL" if found_rec else "PASS", "elenco_rotativo",
            f"personajes recurrentes repetidos en Estilo 3: {', '.join(found_rec)}" if found_rec
            else "100 % elenco secundario rotativo (solo Kiro fijo)")
    if L["min_lines_recurrent"]:
        weak = {s: n for s, n in lines.items() if s in RECURRENT and n < L["min_lines_recurrent"]}
        add("PASS" if not weak else "WARN", "reparto",
            ", ".join(f"{s}={n}" for s, n in sorted(lines.items(), key=lambda x: -x[1]))
            + (f" — débiles: {weak}" if weak else ""))

    # --- Estructura de beats ---
    beat_specs = {
        "long": (
            ("midpoint", "low_point", "climax"),
            "sin campo 'beat' — no se pueden verificar re-ganchos 30/50/70 %",
        ),
        "short_estilo3": (
            ("rule_hook", "newcomer_break", "twist", "payoff"),
            "sin campo 'beat' — se recomienda marcar rule_hook/newcomer_break/twist/payoff",
        ),
    }
    if fmt in beat_specs:
        needed_beats, missing_msg = beat_specs[fmt]
        beats = [b.get("beat") for b in blocks]
        if any(beats):
            for need in needed_beats:
                add("PASS" if need in beats else "WARN", f"beat:{need}",
                    "presente" if need in beats else "falta en el guion")
        else:
            add("WARN", "beats", missing_msg)

    # --- CTA ---
    last = texts[-1].lower() if texts else ""
    last_wc = wcounts[-1] if wcounts else 0
    if fmt == "short_estilo3":
        if str(meta.get("subvariant", "")).upper() == "3C":
            has_verbal_cta = any(tok in last for tok in ("suscr", "dale like", "comenta"))
            add("FAIL" if has_verbal_cta else "PASS", "cierre_cta",
                "subvariante 3C no debe incluir CTA verbal ('suscríbete'/'like'/'comenta')" if has_verbal_cta
                else "cierre poético 3C limpio (0.0 s CTA verbal)")
        else:
            ok = "suscr" in last
            if not ok:
                add("FAIL", "cierre_cta", "falta CTA temático con 'suscríbete' o declarar meta.subvariant='3C'")
            elif last_wc > 10:
                add("WARN", "cierre_cta", f"CTA temático demasiado largo ({last_wc} pal., objetivo ≤ 10 pal. / ≤ 1.8 s)")
            else:
                add("PASS", "cierre_cta", f"CTA temático ultracorto ({last_wc} pal.)")
    else:
        ok = ("suscr" in last or "dale like" in last or "?" in last) if fmt == "short" else ("?" in last)
        if not ok:
            add("FAIL" if fmt == "short" else "WARN", "cierre_cta", "falta cierre CTA o pregunta de comentario")
        elif fmt == "short" and last_wc > 10:
            add("WARN", "cierre_cta", f"bloque CTA largo ({last_wc} pal., objetivo ≤ 10 pal. / ≤ 1.8 s)")
        else:
            add("PASS", "cierre_cta", f"cierre CTA ágil ({last_wc} pal.)")
    if re.search(r"\bdemo\b", last):
        add("FAIL", "cta_meta", "el cierre menciona 'demo' (CTA meta prohibido)")

    return fmt, results


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", type=Path)
    ap.add_argument("--format", choices=["short", "short_estilo3", "long"])
    ap.add_argument("--payoff", action="append", default=[])
    ap.add_argument("--target-seconds", type=float)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    fmt, res = lint(a.script, a.format, a.payoff, a.target_seconds)
    fails = sum(1 for r in res if r[0] == "FAIL")
    warns = sum(1 for r in res if r[0] == "WARN")
    if a.json:
        print(json.dumps({"format": fmt, "fails": fails, "warns": warns,
                          "results": [dict(level=l, check=n, detail=d) for l, n, d in res]},
                         ensure_ascii=False, indent=1))
    else:
        print(f"story_lint · {a.script} · formato={fmt}")
        for l, n, d in res:
            print(f"  [{l:4}] {n:20} {d}")
        print(f"RESULTADO: {'FAIL' if fails else 'PASS'} ({fails} FAIL, {warns} WARN)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
