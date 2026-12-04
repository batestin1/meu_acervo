"""Acervo pessoal de textos — Streamlit + GitHub.

Os textos ficam como arquivos .md num repositório separado do GitHub.
Leitura pública na página principal; publicação em ?admin (com senha).
"""

import datetime as dt
import hmac
import random
import re
import unicodedata

import streamlit as st
from github import Auth, Github, GithubException

# ---------------------------------------------------------------- config
SITE = st.secrets.get("site", {})
TITULO_SITE = SITE.get("titulo", "Meus Textos")
AUTOR = SITE.get("autor", "")

GH = st.secrets["github"]
REPO_NOME = GH["repo"]            # ex.: "seu-usuario/meus-textos"
BRANCH = GH.get("branch", "main")
PASTA = "textos"

CATEGORIAS = ["Poesia", "Conto", "Crônica", "Prosa poética", "Outros"]
NOVA_CAT = "+ Nova categoria…"

st.set_page_config(page_title=TITULO_SITE, page_icon="✒️",
                   layout="centered", initial_sidebar_state="expanded")


# ---------------------------------------------------------------- GitHub
@st.cache_resource
def repo():
    return Github(auth=Auth.Token(GH["token"])).get_repo(REPO_NOME)


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s[:60] or "texto"


def montar_md(meta: dict, corpo: str) -> str:
    cab = [f"{k}: {v}" for k, v in meta.items()]
    return "\n".join(["---", *cab, "---", "", corpo.strip(), ""])


def ler_md(raw: str):
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", raw, re.S)
    if not m:
        return {}, raw.strip()
    meta = {}
    for linha in m.group(1).splitlines():
        if ":" in linha:
            k, v = linha.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, m.group(2).strip()


@st.cache_data(ttl=300, show_spinner="Carregando textos…")
def carregar_textos():
    try:
        arquivos = repo().get_contents(PASTA, ref=BRANCH)
    except GithubException as e:
        if e.status == 404:          # pasta ainda não existe
            return []
        raise
    textos = []
    for f in arquivos:
        if not f.name.endswith(".md"):
            continue
        meta, corpo = ler_md(f.decoded_content.decode("utf-8"))
        textos.append({
            "slug": f.name[:-3], "path": f.path, "sha": f.sha,
            "titulo": meta.get("titulo", f.name[:-3]),
            "categoria": meta.get("categoria", "Outros"),
            "data": meta.get("data", ""),
            "corpo": corpo,
        })
    return sorted(textos, key=lambda t: (t["data"], t["slug"]), reverse=True)


def salvar(titulo, categoria, data, corpo, existente=None):
    meta = {"titulo": " ".join(titulo.split()), "categoria": categoria.strip(), "data": data}
    conteudo = montar_md(meta, corpo)
    r = repo()
    if existente:
        r.update_file(existente["path"], f"Atualiza: {meta['titulo']}",
                      conteudo, existente["sha"], branch=BRANCH)
    else:
        base = f"{data}-{slugify(titulo)}"
        usados = {t["path"] for t in carregar_textos()}
        path, n = f"{PASTA}/{base}.md", 2
        while path in usados:
            path, n = f"{PASTA}/{base}-{n}.md", n + 1
        r.create_file(path, f"Publica: {meta['titulo']}", conteudo, branch=BRANCH)
    carregar_textos.clear()


def excluir(t):
    repo().delete_file(t["path"], f"Remove: {t['titulo']}", t["sha"], branch=BRANCH)
    carregar_textos.clear()


# ---------------------------------------------------------------- helpers
def fmt_data(iso: str) -> str:
    try:
        return dt.date.fromisoformat(iso).strftime("%d/%m/%Y")
    except ValueError:
        return iso


def render_corpo(corpo: str):
    # Verso começando com "-", "*", "1.", "#" ou ">" não vira lista/título.
    corpo = re.sub(r"(?m)^(\s*)([-*+>](?=\s)|#(?=[#\s])|[-=*_](?=[-=*_\s]*$))", r"\1\\\2", corpo)
    corpo = re.sub(r"(?m)^(\s*\d+)([.)])(\s)", r"\1\\\2\3", corpo)
    # Quebra simples vira quebra de verso; linha em branco separa estrofes.
    st.markdown(re.sub(r"(?<!\n)\n(?!\n)", "  \n", corpo))


def ir_para(**params):
    st.query_params.clear()
    st.query_params.update(params)
    st.rerun()


# ---------------------------------------------------------------- leitura
def menu_lateral(textos, atual):
    sb = st.sidebar
    sb.markdown(f"## {TITULO_SITE}")
    if AUTOR:
        sb.caption(f"por {AUTOR}")
    if sb.button("🎲 Poesia aleatória", use_container_width=True):
        st.session_state.pop("sorteado", None)
        ir_para()

    busca = sb.text_input("Buscar", placeholder="título ou trecho…").strip().lower()
    lista = [t for t in textos
             if not busca or busca in t["titulo"].lower() or busca in t["corpo"].lower()]
    if busca:
        sb.caption(f"{len(lista)} resultado(s)")

    por_cat = {}
    for t in lista:
        por_cat.setdefault(t["categoria"], []).append(t)

    for cat in sorted(por_cat):
        aberto = bool(busca) or (atual is not None and atual["categoria"] == cat)
        with sb.expander(f"{cat} ({len(por_cat[cat])})", expanded=aberto):
            for t in sorted(por_cat[cat], key=lambda x: x["titulo"].lower()):
                eh_atual = atual is not None and t["slug"] == atual["slug"]
                if st.button(t["titulo"], key=f"menu_{t['slug']}",
                             type="primary" if eh_atual else "tertiary",
                             use_container_width=True):
                    ir_para(t=t["slug"])


def sortear(textos):
    """Uma poesia aleatória por visita (fica fixa até pedir outra)."""
    slugs = {t["slug"] for t in textos}
    if st.session_state.get("sorteado") not in slugs:
        poesias = [t for t in textos if t["categoria"].lower() == "poesia"] or textos
        st.session_state.sorteado = random.choice(poesias)["slug"]
    return next(t for t in textos if t["slug"] == st.session_state.sorteado)


def mostrar_texto(t):
    st.title(t["titulo"])
    st.caption(f"{t['categoria']} · {fmt_data(t['data'])}" + (f" · {AUTOR}" if AUTOR else ""))
    st.divider()
    render_corpo(t["corpo"])
    st.divider()
    st.caption("Para compartilhar, copie o endereço desta página.")


def pagina_leitura():
    textos = carregar_textos()
    if not textos:
        st.title(TITULO_SITE)
        st.info("Nenhum texto publicado ainda.")
        return

    slug = st.query_params.get("t")
    atual = next((x for x in textos if x["slug"] == slug), None) if slug else None
    if slug and atual is None:
        st.warning("Texto não encontrado — aqui vai uma poesia no lugar.")
    if atual is None:
        atual = sortear(textos)

    menu_lateral(textos, atual)
    mostrar_texto(atual)


# ---------------------------------------------------------------- admin
def logado() -> bool:
    if st.session_state.get("logado"):
        return True
    st.title("Área do autor")
    senha = st.text_input("Senha", type="password")
    if st.button("Entrar", type="primary"):
        if hmac.compare_digest(senha, st.secrets["admin"]["senha"]):
            st.session_state.logado = True
            st.rerun()
        st.error("Senha incorreta.")
    return False


def editor(prefixo, textos, inicial=None):
    inicial = inicial or {}
    titulo = st.text_input("Título", value=inicial.get("titulo", ""), key=f"{prefixo}_tit")

    cats = CATEGORIAS + sorted({t["categoria"] for t in textos} - set(CATEGORIAS))
    cat_ini = inicial.get("categoria", CATEGORIAS[0])
    if cat_ini not in cats:
        cats.append(cat_ini)
    c1, c2 = st.columns(2)
    categoria = c1.selectbox("Categoria", cats + [NOVA_CAT],
                             index=cats.index(cat_ini), key=f"{prefixo}_cat")
    if categoria == NOVA_CAT:
        categoria = c1.text_input("Nome da nova categoria", key=f"{prefixo}_novacat")
    try:
        data_ini = dt.date.fromisoformat(inicial.get("data", ""))
    except ValueError:
        data_ini = dt.date.today()
    data = c2.date_input("Data", value=data_ini, format="DD/MM/YYYY", key=f"{prefixo}_data")

    corpo = st.text_area(
        "Texto", value=inicial.get("corpo", ""), height=420, key=f"{prefixo}_corpo",
        help="Cada quebra de linha vira um verso; linha em branco separa estrofes. "
             "Aceita Markdown: **negrito**, *itálico*.")

    with st.expander("Pré-visualizar"):
        st.subheader(titulo or "(sem título)")
        render_corpo(corpo)

    return titulo, categoria, data.isoformat(), corpo


def pagina_admin():
    if not logado():
        return

    topo1, topo2 = st.columns([3, 1])
    topo1.title("Área do autor")
    if topo2.button("Ver site"):
        ir_para()

    if msg := st.session_state.pop("aviso", None):
        st.success(msg)

    textos = carregar_textos()
    aba_novo, aba_editar = st.tabs(["✍️ Novo texto", "📝 Editar ou excluir"])

    with aba_novo:
        v = st.session_state.get("versao_form", 0)   # muda a cada publicação → limpa o form
        titulo, cat, data, corpo = editor(f"novo{v}", textos)
        if st.button("Publicar", type="primary", key=f"pub{v}"):
            if not titulo.strip() or not corpo.strip() or not cat.strip():
                st.error("Preencha título, categoria e texto.")
            else:
                with st.spinner("Salvando no GitHub…"):
                    salvar(titulo, cat, data, corpo)
                st.session_state.versao_form = v + 1
                st.session_state.aviso = f"“{titulo}” publicado!"
                st.rerun()

    with aba_editar:
        if not textos:
            st.info("Nenhum texto ainda.")
            return
        opcoes = {f"{t['titulo']} ({fmt_data(t['data'])})": t for t in textos}
        t = opcoes[st.selectbox("Escolha o texto", list(opcoes))]
        titulo, cat, data, corpo = editor(f"ed_{t['slug']}", textos, t)

        c1, c2 = st.columns(2)
        if c1.button("Salvar alterações", type="primary", key=f"salv_{t['slug']}"):
            if not titulo.strip() or not corpo.strip() or not cat.strip():
                st.error("Preencha título, categoria e texto.")
            else:
                with st.spinner("Salvando no GitHub…"):
                    salvar(titulo, cat, data, corpo, existente=t)
                st.session_state.aviso = "Alterações salvas!"
                st.rerun()
        with c2:
            ok = st.checkbox("Confirmo a exclusão", key=f"conf_{t['slug']}")
            if st.button("Excluir texto", disabled=not ok, key=f"del_{t['slug']}"):
                with st.spinner("Excluindo…"):
                    excluir(t)
                st.session_state.aviso = "Texto excluído."
                st.rerun()

    st.divider()
    if st.button("Recarregar textos do GitHub"):
        carregar_textos.clear()
        st.rerun()


# ---------------------------------------------------------------- roteamento
if "admin" in st.query_params:
    pagina_admin()
else:
    pagina_leitura()
