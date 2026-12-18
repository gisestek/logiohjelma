"""Kevyt Markdown-tyyppinen muotoilu ohjesivuille. Kaikki teksti suojataan ensin (ei HTML:ää)."""
import re

from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils.text import slugify

_LINKKI = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_LIHAVA = re.compile(r"\*\*(.+?)\*\*")
_KURSIIVI = re.compile(r"(?<![*\w])_(.+?)_(?![\w])")
_KOODI = re.compile(r"`([^`]+)`")
_ANKKURI = re.compile(r"\s*\{#([\w-]+)\}\s*$")


def _rivin_sisalto(teksti):
    t = escape(teksti)
    t = _KOODI.sub(r"<code>\1</code>", t)
    t = _LIHAVA.sub(r"<b>\1</b>", t)
    t = _KURSIIVI.sub(r"<i>\1</i>", t)

    def linkki(m):
        osoite = m.group(2)
        if not (osoite.startswith("/") or osoite.startswith("#") or osoite.startswith("https://")):
            return m.group(1)
        return f'<a href="{osoite}">{m.group(1)}</a>'

    return _LINKKI.sub(linkki, t)


def muotoile(lahde):
    html, lista, kappale = [], None, []

    def sulje_kappale():
        if kappale:
            html.append("<p>" + "<br>".join(_rivin_sisalto(r) for r in kappale) + "</p>")
            kappale.clear()

    def sulje_lista():
        nonlocal lista
        if lista:
            html.append(f"</{lista}>")
            lista = None

    for rivi in (lahde or "").replace("\r\n", "\n").split("\n"):
        r = rivi.rstrip()
        otsikko = re.match(r"^(#{1,3})\s+(.*)$", r)
        luettelo = re.match(r"^\s*[-*]\s+(.*)$", r)
        numero = re.match(r"^\s*\d+[.)]\s+(.*)$", r)
        if otsikko:
            sulje_kappale(); sulje_lista()
            taso = len(otsikko.group(1)) + 1
            teksti = otsikko.group(2)
            m = _ANKKURI.search(teksti)
            ankkuri = m.group(1) if m else slugify(teksti)
            teksti = _ANKKURI.sub("", teksti)
            html.append(f'<h{taso} id="{escape(ankkuri)}">{_rivin_sisalto(teksti)}</h{taso}>')
        elif luettelo or numero:
            sulje_kappale()
            tyyppi = "ul" if luettelo else "ol"
            if lista != tyyppi:
                sulje_lista()
                html.append(f"<{tyyppi}>")
                lista = tyyppi
            html.append(f"<li>{_rivin_sisalto((luettelo or numero).group(1))}</li>")
        elif not r.strip():
            sulje_kappale(); sulje_lista()
        else:
            sulje_lista()
            kappale.append(r)
    sulje_kappale(); sulje_lista()
    return mark_safe("\n".join(html))
