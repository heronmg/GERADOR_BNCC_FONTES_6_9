import base64
# -*- coding: utf-8 -*-
import io
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from .bncc_catalogo import BNCC_CATALOGO, DISCIPLINA_PROFILES
from .gemini_service import generate_multidisciplinary_exam
from .templates_latex import (
    build_config_cabecalho,
    render_gabarito_tex,
    render_prova_tex,
    render_slides_tex,
)

app = FastAPI(title="Gerador de Provas Multidisciplinar — BNCC (6º ao 9º Ano)")

BASE_DIR = os.path.dirname(__file__)
STATIC_DIR = os.path.join(BASE_DIR, "static")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

PRESET_SCHOOLS = {
    "FPS": {
        "nome": "EMEF Prof. Francisco de Paula Santos",
        "logo": "FPS.png",
    },
    "HELO": {
        "nome": "EMEF Profª Heloisa de Castro Encarnação Pinto Barboza",
        "logo": "HELO.png",
    },
    "JOAQUIM": {
        "nome": "EMEF Prof. Joaquim de Campos",
        "logo": "JOAQUIM.png",
    },
    "ANA": {
        "nome": "EMEIEF Profª Ana de Barros Sernigói",
        "logo": "ANA.png",
    },
}


@app.get("/", response_class=HTMLResponse)
def index():
    with open(os.path.join(STATIC_DIR, "index.html"), "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/health")
def health():
    has_server_key = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    return {"status": "ok", "has_server_key": has_server_key}


@app.get("/api/catalogo")
def get_catalogo():
    return {
        "profiles": DISCIPLINA_PROFILES,
        "bncc": BNCC_CATALOGO,
    }


@app.get("/assets/{filename}")
def get_asset(filename: str):
    safe_name = os.path.basename(filename)
    path = os.path.join(ASSETS_DIR, safe_name)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
    return FileResponse(path)


@app.post("/api/generate-exam")
async def api_generate_exam(
    disciplina: str = Form("Matemática"),
    ano_serie: str = Form("6º Ano"),
    habilidades: str = Form(...),
    qtd_objetivas: int = Form(4),
    qtd_dissertativas_itens: int = Form(2),
    qtd_dissertativas_unicas: int = Form(2),
    qtd_textos_base: int = Form(1),
    dificuldade: str = Form("Equilibrada (Fácil, Média e Difícil)"),
    observacoes: str = Form(""),
    incluir_visuais: bool = Form(True),
    api_key: Optional[str] = Form(None),
):
    key = (api_key or "").strip() or os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise HTTPException(
            status_code=400,
            detail="Informe sua chave da Gemini API (Google AI Studio) ou configure GEMINI_API_KEY no servidor.",
        )

    total = qtd_objetivas + qtd_dissertativas_itens + qtd_dissertativas_unicas
    if not (1 <= total <= 25):
        raise HTTPException(status_code=400, detail="O total de questões deve ficar entre 1 e 25.")

    try:
        result = generate_multidisciplinary_exam(
            api_key=key,
            disciplina=disciplina,
            ano_serie=ano_serie,
            habilidades=habilidades,
            qtd_objetivas=qtd_objetivas,
            qtd_dissertativas_itens=qtd_dissertativas_itens,
            qtd_dissertativas_unicas=qtd_dissertativas_unicas,
            qtd_textos_base=qtd_textos_base,
            dificuldade=dificuldade,
            observacoes=observacoes,
            incluir_visuais=incluir_visuais,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao gerar prova com Gemini: {str(e)}")


def run_pdflatex(workdir: str, tex_filename: str):
    for _ in range(2):
        proc = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", tex_filename],
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            tail = "\n".join(proc.stdout.splitlines()[-25:])
            raise RuntimeError(f"Falha ao compilar {tex_filename}:\n{tail}")


@app.post("/api/compile-pdfs")
async def api_compile_pdfs(
    escola_preset: str = Form("HELO"),
    escola_nome: str = Form("EMEF Profª Heloisa de Castro Encarnação Pinto Barboza"),
    professor_nome: str = Form("Prof. Heron Gonzalez"),
    disciplina: str = Form("Matemática"),
    ano_serie: str = Form("6º Ano"),
    titulo_prova: str = Form("Prova Bimestral - 4º Bimestre"),
    instrucoes: str = Form("Leia cada questão com atenção. Boa prova!"),
    layout: str = Form("1col"),
    estilo_dissertativa: str = Form("linhas"),
    mostrar_bncc: bool = Form(False),
    incluir_slides: bool = Form(False),
    incluir_latex: bool = Form(False),
    textos_json: str = Form("[]"),
    questoes_json: str = Form(...),
    logo_file: Optional[UploadFile] = File(None),
):
    try:
        questoes = json.loads(questoes_json)
        textos_base = json.loads(textos_json or "[]")
    except Exception:
        raise HTTPException(status_code=400, detail="JSON de questões ou textos inválido.")

    if not questoes:
        raise HTTPException(status_code=400, detail="Adicione pelo menos uma questão.")

    with tempfile.TemporaryDirectory(prefix="bncc_multi_pdf_") as tmpdir:
        logo_filename = "LOGO_AUSENTE.png"
        if logo_file and logo_file.filename:
            ext = os.path.splitext(logo_file.filename)[1].lower() or ".png"
            logo_filename = f"logo_custom{ext}"
            with open(os.path.join(tmpdir, logo_filename), "wb") as lf:
                lf.write(await logo_file.read())
        elif escola_preset in PRESET_SCHOOLS:
            preset_logo = PRESET_SCHOOLS[escola_preset]["logo"]
            src_logo = os.path.join(ASSETS_DIR, preset_logo)
            if os.path.isfile(src_logo):
                shutil.copy2(src_logo, os.path.join(tmpdir, preset_logo))
                logo_filename = preset_logo

        config_tex = build_config_cabecalho(
            escola_nome=escola_nome,
            logo_filename=logo_filename,
            professor_nome=professor_nome,
            ano_serie=ano_serie,
            disciplina=disciplina,
            titulo_prova=titulo_prova,
            instrucoes=instrucoes,
        )
        prova_tex = render_prova_tex(
            questions=questoes,
            textos_base=textos_base,
            layout=layout,
            estilo_dissertativa=estilo_dissertativa,
            mostrar_bncc=mostrar_bncc,
        )
        gab_tex = render_gabarito_tex(questoes)

        files_to_write = {
            "config_cabecalho.tex": config_tex,
            "Prova.tex": prova_tex,
            "Gabarito_Resolucao.tex": gab_tex,
        }
        pdfs_to_build = ["Prova.tex", "Gabarito_Resolucao.tex"]

        if incluir_slides:
            files_to_write["Slides_Correcao.tex"] = render_slides_tex(questoes)
            pdfs_to_build.append("Slides_Correcao.tex")

        for fname, content in files_to_write.items():
            with open(os.path.join(tmpdir, fname), "w", encoding="utf-8") as f:
                f.write(content)

        try:
            for tex_name in pdfs_to_build:
                run_pdflatex(tmpdir, tex_name)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

        output_files = []
        for tex_name in pdfs_to_build:
            pdf_name = tex_name.replace(".tex", ".pdf")
            with open(os.path.join(tmpdir, pdf_name), "rb") as pf:
                output_files.append({
                    "filename": pdf_name,
                    "mime": "application/pdf",
                    "b64": base64.b64encode(pf.read()).decode("ascii"),
                })

        if incluir_latex:
            for tex_name in files_to_write:
                with open(os.path.join(tmpdir, tex_name), "rb") as tf:
                    output_files.append({
                        "filename": tex_name,
                        "mime": "text/plain;charset=utf-8",
                        "b64": base64.b64encode(tf.read()).decode("ascii"),
                    })

        return JSONResponse({"files": output_files})
