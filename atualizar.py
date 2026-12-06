#!/usr/bin/env python3
"""Robô de resultados das loterias.
Roda no GitHub Actions, busca os últimos resultados e grava em resultados.json.
Só usa a biblioteca padrão do Python. Se uma fonte falhar, os dados antigos são mantidos."""
import json, re, sys, time, html, datetime, urllib.request

ARQ = 'resultados.json'
MAX_LINHAS = 120
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
G = 'https://loteriaguru.com/'
MES = {'jan': 1, 'fev': 2, 'mar': 3, 'abr': 4, 'mai': 5, 'jun': 6, 'jul': 7, 'ago': 8, 'set': 9, 'out': 10, 'nov': 11, 'dez': 12}
MES_ES = {'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4, 'mayo': 5, 'junio': 6, 'julio': 7,
          'agosto': 8, 'septiembre': 9, 'octubre': 10, 'noviembre': 11, 'diciembre': 12}

# id do jogo no app: (dezenas sorteadas, menor, maior, tipo, parâmetro)
JOGOS = {
    # Caixa (API oficial; se falhar, API alternativa)
    'lotinha':    (15, 1, 25, 'caixa', 'lotofacil'),
    'quinafacil': (5, 1, 25, 'caixa', 'lotofacil'),
    'super5':     (5, 1, 80, 'caixa', 'quina'),
    'super6':     (6, 1, 60, 'caixa', 'megasena'),
    'diaale':     (7, 1, 31, 'caixa', 'diadesorte'),
    'duplo6':     (6, 1, 50, 'caixa', 'duplasena'),
    'maniajogo':  (20, 0, 99, 'caixa', 'lotomania'),
    'maniatime':  (7, 1, 80, 'caixa', 'timemania'),
    'milionario': (6, 1, 50, 'caixa', 'maismilionaria'),
    # Internacionais (páginas de histórico do Loteria Guru)
    'kinoloto':   (14, 1, 25, 'guru', G + 'chile-resultados-loteria/cl-kino/cl-kino-historico-de-resultados'),
    'megakino':   (14, 1, 25, 'guru', G + 'chile-resultados-loteria/cl-kino/cl-kino-historico-de-resultados'),
    'rekino':     (14, 1, 25, 'guru', G + 'chile-resultados-loteria/cl-rekino/cl-rekino-historico-de-resultados'),
    'tinka':      (6, 1, 53, 'guru', G + 'peru-resultados-loteria/pe-tinka/pe-tinka-historico-de-resultados'),
    'superball':  (4, 1, 80, 'guru', G + 'sri-lanka-resultados-loteria/lk-super-ball/lk-super-ball-historico-de-resultados'),
    'kotipathi':  (4, 1, 77, 'guru', G + 'sri-lanka-resultados-loteria/lk-ada-kotipathi/lk-ada-kotipathi-historico-de-resultados'),
    'supersix':   (6, 1, 28, 'guru', G + 'sao-vicente-e-granadinas-resultados-loteria/vc-super-6/vc-super-6-historico-de-resultados'),
    'stlucia':    (4, 1, 22, 'guru', G + 'santa-lucia-resultados-loteria/lc-double-daily-grand/lc-double-daily-grand-historico-de-resultados'),
    'triplo6':    (6, 1, 56, 'guru', G + 'mexico-resultados-loteria/mx-melate/mx-melate-historico-de-resultados'),
    'megapower':  (5, 1, 69, 'guru', G + 'estados-unidos-resultados-loteria/us-powerball/us-powerball-historico-de-resultados'),
    'lotocash':   (5, 1, 60, 'guru', G + 'estados-unidos-resultados-loteria/us-cash4life-ny/us-cash4life-ny-historico-de-resultados'),
    # New York Lotto (arquivo do ano no nylottery.org)
    'novaloto':   (6, 1, 59, 'ny', 'https://www.nylottery.org/es/lotto/numeros-ganadores-anteriores'),
}
# Chispaloto, Clássico, Premios Especiales, Chao Jefe, Lotinha Arg./Esp., Super Mega,
# Mega Lotto, Loto 6/42, Grande Loto e AF Loto: ainda sem fonte automática (colar no app).


def baixar(url, tentativas=3):
    erro = None
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'pt-BR,pt;q=0.9,es;q=0.8'})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:  # noqa
            erro = e
            time.sleep(2 + 2 * i)
    raise RuntimeError('falha ao baixar %s: %s' % (url, erro))


def texto(h):
    h = re.sub(r'(?is)<(script|style|noscript).*?</\1>', ' ', h)
    h = re.sub(r'<[^>]+>', ' ', h)
    return html.unescape(h)


def nums_validos(seg, pick, mn, mx):
    out = []
    for x in re.findall(r'\d+', seg):
        v = int(x)
        if mn <= v <= mx and v not in out:
            out.append(v)
            if len(out) == pick:
                break
    return out if len(out) == pick else None


def parse_guru(t, pick, mn, mx):
    rx = re.compile(r'(\d{1,2})\s+(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\.?\s+(20\d\d)', re.I)
    pos = list(rx.finditer(t))
    hoje = datetime.date.today() + datetime.timedelta(days=1)
    out, vistos = [], set()
    for i, m in enumerate(pos):
        fim = pos[i + 1].start() if i + 1 < len(pos) else len(t)
        seg = re.split(r'Anterior|Números vencedores|Próximo|Proximo|Página|Pagina', t[m.end():fim], flags=re.I)[0]
        try:
            d = datetime.date(int(m.group(3)), MES[m.group(2).lower()], int(m.group(1)))
        except ValueError:
            continue
        if d > hoje or d in vistos:
            continue
        n = nums_validos(seg, pick, mn, mx)
        if n:
            vistos.add(d)
            out.append((None, d, n))
    return out


def parse_ny(t, pick, mn, mx):
    rx = re.compile(r'(\d{1,2})\s+de\s+(%s)\s+de\s+(20\d\d)' % '|'.join(MES_ES), re.I)
    pos = list(rx.finditer(t))
    hoje = datetime.date.today() + datetime.timedelta(days=1)
    out, vistos = [], set()
    for i, m in enumerate(pos):
        fim = pos[i + 1].start() if i + 1 < len(pos) else len(t)
        d = datetime.date(int(m.group(3)), MES_ES[m.group(2).lower()], int(m.group(1)))
        if d > hoje or d in vistos:
            continue
        n = nums_validos(t[m.end():fim], pick, mn, mx)
        if n and n == sorted(n):
            vistos.add(d)
            out.append((None, d, n))
    return out


def jget(url):
    return json.loads(baixar(url, 2))


def caixa_um(mod, num=None):
    urls = ['https://servicebus2.caixa.gov.br/portaldeloterias/api/%s%s' % (mod, ('/%s' % num) if num else ''),
            'https://loteriascaixa-api.herokuapp.com/api/%s/%s' % (mod, num if num else 'latest')]
    for url in urls:
        try:
            return jget(url)
        except Exception:
            continue
    raise RuntimeError('API da Caixa indisponível para %s' % mod)


def desmonta(j, ordem):
    lista = None
    if ordem:
        lista = j.get('dezenasSorteadasOrdemSorteio') or j.get('dezenasOrdemSorteio')
    lista = lista or j.get('listaDezenas') or j.get('dezenas') or []
    conc = int(j.get('numero') or j.get('concurso'))
    ds = j.get('dataApuracao') or j.get('data')
    d = datetime.datetime.strptime(ds, '%d/%m/%Y').date()
    return conc, d, [int(x) for x in lista]


def buscar_caixa(mod, pick, mn, mx, ordem, ultimo_conhecido, quantos=40):
    atual = desmonta(caixa_um(mod), ordem)
    res = [atual]
    c = atual[0] - 1
    parada = max(ultimo_conhecido, atual[0] - quantos)
    while c > parada and len(res) < quantos:
        try:
            res.append(desmonta(caixa_um(mod, c), ordem))
        except Exception:
            break
        c -= 1
        time.sleep(0.4)
    out = []
    for conc, d, n in res:
        n = n[:pick]
        if len(n) == pick and len(set(n)) == pick and all(mn <= v <= mx for v in n):
            out.append((conc, d, n))
    return out


def linha(conc, d, n):
    return '%s%s: %s' % (('%d ' % conc) if conc else '', d.strftime('%d/%m/%Y'), ' '.join('%02d' % v for v in n))


def chave(l):
    m = re.search(r'(\d{2})/(\d{2})/(\d{4})', l)
    return m.group(3) + m.group(2) + m.group(1) if m else '0'


def juntar(antigas, novas):
    por_data = {}
    for l in antigas + novas:  # as novas vencem
        por_data[chave(l)] = l
    return [por_data[k] for k in sorted(por_data, reverse=True)][:MAX_LINHAS]


def main():
    salvar = '--sem-salvar' not in sys.argv
    try:
        dados = json.load(open(ARQ, encoding='utf-8'))
    except Exception:
        dados = {'jogos': {}}
    dados.setdefault('jogos', {})
    cache = {}
    for jid, (pick, mn, mx, tipo, par) in JOGOS.items():
        j = dados['jogos'].setdefault(jid, {'linhas': []})
        antigas = j.get('linhas', [])
        try:
            if tipo == 'caixa':
                ordem = jid == 'quinafacil'
                ult = 0
                for l in antigas[:1]:
                    m = re.match(r'(\d+) ', l)
                    ult = int(m.group(1)) if m else 0
                novos = buscar_caixa(par, pick, mn, mx, ordem, ult)
            else:
                if par not in cache:
                    cache[par] = baixar(par)
                t = texto(cache[par])
                novos = (parse_guru if tipo == 'guru' else parse_ny)(t, pick, mn, mx)
            if not novos:
                raise RuntimeError('nenhum resultado reconhecido na página')
            j['linhas'] = juntar(antigas, [linha(c, d, n) for c, d, n in novos])
            j['ultimo'] = re.search(r'\d{2}/\d{2}/\d{4}', j['linhas'][0]).group(0)
            j['ok'] = True
            j.pop('erro', None)
            print('OK   %-11s %3d linhas, último %s' % (jid, len(j['linhas']), j['ultimo']))
        except Exception as e:  # mantém o que já existia
            j['ok'] = False
            j['erro'] = str(e)[:200]
            print('ERRO %-11s %s' % (jid, j['erro']))
    dados['atualizado'] = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    if salvar:
        with open(ARQ, 'w', encoding='utf-8') as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
