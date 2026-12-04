# Gerador de Provas BNCC — PNLD 2024 Completo (6º ao 9º Ano)

Aplicação web em **FastAPI + LaTeX + Gemini** para gerar provas, gabaritos comentados e slides de correção em PDF para **todas as 8 disciplinas do Ensino Fundamental II (6º ao 9º Ano)**, alinhadas à **BNCC** e ao banco curricular leve das coleções **PNLD 2024 (Editora Moderna)**:

- **Matemática** (*Araribá Conecta – Matemática*)
- **Língua Portuguesa** (*Araribá Conecta – Português*)
- **Ciências** (*Araribá Conecta – Ciências*)
- **História** (*Araribá Conecta – História*)
- **Geografia** (*Araribá Conecta – Geografia*)
- **Língua Inglesa** (*Se Liga na Língua Inglesa – New Beyond Words*)
- **Educação Física** (*Se Liga na Educação Física*)
- **Arte** (*Araribá Conecta – Arte*)

## Deploy no Render (via GitHub + Docker)

1. Suba esta pasta para um repositório novo no GitHub.
2. No [Render](https://render.com), clique em **New + → Web Service** e conecte o repositório.
3. Em **Language / Runtime**, selecione **Docker** (o `Dockerfile` já instala o `texlive` + Python e usa `${PORT:-8080}` automaticamente).
4. Em **Environment Variables**, adicione `GEMINI_API_KEY` com a sua chave da API Gemini (opcional: também pode ser informada na interface web).
5. Em **Health Check Path**, informe `/api/health` e clique em **Create Web Service**.

## Como rodar localmente (Docker)

```bash
docker build -t gerador-provas-bncc-pnld2024 .
docker run -p 8080:8080 -e GEMINI_API_KEY="$GEMINI_API_KEY" gerador-provas-bncc-pnld2024
```

Acesse `http://localhost:8080`.
