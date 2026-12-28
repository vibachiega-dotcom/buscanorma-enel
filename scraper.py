import json
import re
from datetime import datetime
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

FONTES = [
    {"estado": "SP", "url": "https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html"},
    {"estado": "CE", "url": "https://www.eneldistribuicao.com.br/ce/normastecnicas.aspx"},
    {"estado": "RJ", "url": "https://www.eneldistribuicao.com.br/rj/NormasTecnicas.aspx"},
]

def limpar_texto(texto):
    return re.sub(r"\s+", " ", texto or "").strip()

def extrair_normas():
    resultados = []
    vistas = set()

    for fonte in FONTES:
        estado = fonte["estado"]
        url_base = fonte["url"]
        print(f"Lendo {estado}: {url_base}")
        try:
            resp = requests.get(url_base, headers=HEADERS, timeout=30)
            resp.raise_for_status()
        except Exception as e:
            print(f"Erro ao acessar {estado}: {e}")
            continue

        soup = BeautifulSoup(resp.text, "html.parser")

        # 1) Leitura de tabelas estruturadas (como o padrão RJ/CE)
        for tr in soup.find_all("tr"):
            link_tag = tr.find("a", href=True)
            if not link_tag:
                continue
            href = link_tag["href"].strip()
            if ".pdf" not in href.lower() and "download" not in link_tag.get_text(strip=True).lower():
                continue

            url_pdf = urljoin(url_base, href)
            if url_pdf in vistas:
                continue

            tds = [limpar_texto(td.get_text()) for td in tr.find_all(["td", "th"])]
            codigo = tds[0] if len(tds) >= 1 else ""
            descricao = tds[1] if len(tds) >= 2 else limpar_texto(link_tag.get_text())
            revisao = tds[2] if len(tds) >= 3 else ""

            # Tenta capturar o título da seção/acordeão acima da tabela
            categoria = "Normas Técnicas"
            titulo_pai = tr.find_previous(["h2", "h3", "h4", "button", "summary"])
            if titulo_pai:
                categoria = limpar_texto(titulo_pai.get_text())[:120]

            if codigo or descricao:
                vistas.add(url_pdf)
                resultados.append({
                    "estado": estado,
                    "categoria": categoria,
                    "codigo": codigo,
                    "descricao": descricao,
                    "revisao": revisao,
                    "url": url_pdf,
                })

        # 2) Fallback: links soltos de PDF que não estavam dentro de <table> (comum em SP)
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if ".pdf" not in href.lower():
                continue
            url_pdf = urljoin(url_base, href)
            if url_pdf in vistas:
                continue

            texto = limpar_texto(a.get_text())
            if not texto or len(texto) < 4:
                continue

            vistas.add(url_pdf)
            resultados.append({
                "estado": estado,
                "categoria": "Normas Técnicas",
                "codigo": "",
                "descricao": texto,
                "revisao": "",
                "url": url_pdf,
            })

    saida = {
        "atualizado_em": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "total": len(resultados),
        "normas": resultados,
    }

    with open("normas.json", "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=2)

    print(f"Concluído! {len(resultados)} documentos salvos em normas.json")

if __name__ == "__main__":
    extrair_normas()
