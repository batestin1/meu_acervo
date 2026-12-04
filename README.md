# Meu acervo de textos

Site pessoal de textos e poesias. Os textos são salvos como `.md` num repositório separado do GitHub.

## Passo a passo (uma vez só)

1. **Crie 2 repositórios no GitHub**
   - `meu-acervo` → com estes arquivos (código).
   - `meus-textos` → vazio, com um README (pode ser privado).
2. **Crie um token**: GitHub → Settings → Developer settings → Fine-grained tokens.
   Acesso só ao repositório `meus-textos`, permissão **Contents: Read and write**.
3. **Deploy**: em share.streamlit.io → New app → escolha `meu-acervo` e `app.py`.
4. Em **Advanced settings → Secrets**, cole o conteúdo de `.streamlit/secrets.toml.example` com seus dados.

## Uso

- Site público: `https://SEU-APP.streamlit.app`
- Publicar/editar: `https://SEU-APP.streamlit.app/?admin`

Cada quebra de linha vira um verso; linha em branco separa estrofes. Aceita **negrito** e *itálico*.
