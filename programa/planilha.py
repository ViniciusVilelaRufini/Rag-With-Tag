"""Lê e escreve planilhas .xlsx com a biblioteca padrão do Python. Só texto: sem fórmulas nem macros."""
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

MAXIMO = 60 * 1024 * 1024  # tamanho aberto: um .xlsx é um zip e pode esconder um arquivo enorme
CELULA = 32767  # limite do Excel
P = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


class PlanilhaInvalida(ValueError):
    pass


def _letra(n):
    texto = ""
    while n:
        n, resto = divmod(n - 1, 26)
        texto = chr(65 + resto) + texto
    return texto


def _texto(valor):
    limpo = re.sub(r"[^\t\n\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", str(valor))
    # O Excel lê _x000A_ como um caractere; proteger evita que o texto da pessoa mude
    return escape(re.sub(r"_(?=x[0-9A-Fa-f]{4}_)", "_x005F_", limpo))


def escrever(abas):
    """abas: [(nome, larguras, linhas)]. A primeira linha é o cabeçalho."""
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        def por(nome, xml):
            z.writestr(nome, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + xml)
        numeros = range(1, len(abas) + 1)
        por("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for n in numeros) + "</Types>")
        rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        raiz = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        por("_rels/.rels", f'{raiz}<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        por("xl/_rels/workbook.xml.rels", raiz + "".join(f'<Relationship Id="rId{n}" Type="{rel}/worksheet" Target="worksheets/sheet{n}.xml"/>' for n in numeros)
            + f'<Relationship Id="rId{len(abas) + 1}" Type="{rel}/styles" Target="styles.xml"/></Relationships>')
        por("xl/workbook.xml", f'<workbook xmlns="{P[1:-1]}" xmlns:r="{rel}"><sheets>'
            + "".join(f'<sheet name="{_texto(nome)}" sheetId="{n}" r:id="rId{n}"/>' for n, (nome, _, _) in zip(numeros, abas)) + "</sheets></workbook>")
        por("xl/styles.xml", f'<styleSheet xmlns="{P[1:-1]}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="49" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
            '<xf numFmtId="49" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
        for n, (_, larguras, linhas) in zip(numeros, abas):
            corpo = "".join(f'<row r="{i}">' + "".join(
                f'<c r="{_letra(j)}{i}" s="{1 if i == 1 else 0}" t="inlineStr"><is><t xml:space="preserve">{_texto(v)}</t></is></c>' for j, v in enumerate(linha, 1) if v != "") + "</row>"
                for i, linha in enumerate(linhas, 1))
            por(f"xl/worksheets/sheet{n}.xml", f'<worksheet xmlns="{P[1:-1]}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>'
                + "".join(f'<col min="{j}" max="{j}" width="{w}" style="0" customWidth="1"/>' for j, w in enumerate(larguras, 1)) + f"</cols><sheetData>{corpo}</sheetData></worksheet>")
    return saida.getvalue()


def ler(conteudo):
    """{nome da aba: [linhas]}, tudo como texto."""
    try:
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            if sum(i.file_size for i in z.infolist()) > MAXIMO:
                raise PlanilhaInvalida("A planilha é grande demais.")

            def abrir(nome):
                xml = z.read(nome)
                if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                    raise PlanilhaInvalida("A planilha tem conteúdo que o painel não aceita.")
                return ET.fromstring(xml)

            def junto(no):  # texto com partes formatadas; ignora a leitura fonética do japonês
                texto = "".join(t.text or "" for filho in no if filho.tag in (P + "t", P + "r") for t in ([filho] if filho.tag == P + "t" else filho.iter(P + "t")))
                return re.sub(r"_x([0-9A-Fa-f]{4})_", lambda m: chr(int(m[1], 16)), texto)
            comuns = [junto(si) for si in abrir("xl/sharedStrings.xml")] if "xl/sharedStrings.xml" in z.namelist() else []
            alvos = {r.get("Id"): r.get("Target") for r in abrir("xl/_rels/workbook.xml.rels")}
            abas = {}
            for aba in abrir("xl/workbook.xml").iter(P + "sheet"):
                alvo = alvos[aba.get(R + "id")]
                linhas = []
                for linha in abrir(alvo.lstrip("/") if alvo.startswith("/") else "xl/" + alvo).iter(P + "row"):
                    numero = int(linha.get("r") or len(linhas) + 1)
                    if numero > 50_000:
                        raise PlanilhaInvalida("A planilha tem linhas demais.")
                    linhas += [[] for _ in range(numero - len(linhas) - 1)]
                    valores = []
                    for c in linha.iter(P + "c"):
                        coluna = 0
                        for letra in re.match(r"[A-Z]*", c.get("r") or "")[0]:
                            coluna = coluna * 26 + ord(letra) - 64
                        coluna = coluna or len(valores) + 1
                        if coluna > 100:
                            break
                        v, tipo = c.find(P + "v"), c.get("t")
                        bruto = v.text or "" if v is not None else ""
                        if tipo == "s":
                            bruto = comuns[int(bruto)] if bruto else ""
                        elif tipo == "inlineStr":
                            bruto = junto(c.find(P + "is")) if c.find(P + "is") is not None else ""
                        elif tipo == "e":
                            bruto = ""
                        elif tipo not in ("str", "b") and re.fullmatch(r"-?\d+\.0+", bruto):
                            bruto = bruto.split(".")[0]
                        valores += [""] * (coluna - len(valores) - 1) + [bruto]
                    linhas.append(valores)
                abas[aba.get("name")] = linhas
            return abas
    except PlanilhaInvalida:
        raise
    except (zipfile.BadZipFile, KeyError, ET.ParseError, IndexError, ValueError, NotImplementedError, RuntimeError):
        raise PlanilhaInvalida("Não consegui ler o arquivo. Abra no Excel, salve como .xlsx e tente de novo.") from None
