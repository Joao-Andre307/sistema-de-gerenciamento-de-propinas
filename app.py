from flask import Flask, render_template, request, redirect, url_for, flash
from datetime import datetime
import sqlite3
import os

app = Flask(__name__)
app.secret_key = "propinas_secret_key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")


# ===================== BASE DE DADOS =====================
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def iniciar_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS alunos (
            id INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            valor_total REAL NOT NULL,
            valor_pago REAL NOT NULL DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pagamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            valor REAL NOT NULL,
            mes TEXT NOT NULL,
            data TEXT NOT NULL,
            FOREIGN KEY (aluno_id) REFERENCES alunos(id)
        )
    """)
    conn.commit()
    conn.close()


# ===================== FUNÇÕES (mesma lógica do código original) =====================

def cadastrar_aluno(id_aluno, nome, valor_total):
    conn = get_db()
    existe = conn.execute("SELECT id FROM alunos WHERE id = ?", (id_aluno,)).fetchone()
    if existe:
        conn.close()
        return False, "Já existe um aluno com esse ID!"

    conn.execute(
        "INSERT INTO alunos (id, nome, valor_total, valor_pago) VALUES (?, ?, ?, 0)",
        (id_aluno, nome.strip(), valor_total)
    )
    conn.commit()
    conn.close()
    return True, "Aluno cadastrado com sucesso!"


def registrar_pagamento(id_buscado, valor):
    conn = get_db()
    aluno = conn.execute("SELECT * FROM alunos WHERE id = ?", (id_buscado,)).fetchone()

    if not aluno:
        conn.close()
        return False, "Aluno não encontrado!"

    agora = datetime.now()
    mes_ano = agora.strftime("%B de %Y")
    data_completa = agora.strftime("%d/%m/%Y %H:%M")

    conn.execute("UPDATE alunos SET valor_pago = valor_pago + ? WHERE id = ?", (valor, id_buscado))
    conn.execute(
        "INSERT INTO pagamentos (aluno_id, valor, mes, data) VALUES (?, ?, ?, ?)",
        (id_buscado, valor, mes_ano, data_completa)
    )
    conn.commit()
    conn.close()
    return True, f"Pagamento de {valor:.2f} Kz registado em {data_completa}!"


def listar_alunos():
    conn = get_db()
    alunos = conn.execute("SELECT * FROM alunos ORDER BY nome").fetchall()
    conn.close()
    return alunos


def listar_devedores():
    conn = get_db()
    devedores = conn.execute(
        "SELECT * FROM alunos WHERE valor_pago < valor_total ORDER BY nome"
    ).fetchall()
    conn.close()
    return devedores


def listar_regularizados():
    conn = get_db()
    regularizados = conn.execute(
        "SELECT * FROM alunos WHERE valor_pago >= valor_total ORDER BY nome"
    ).fetchall()
    conn.close()
    return regularizados


def procurar_aluno(entrada):
    conn = get_db()
    aluno = None
    if entrada.isdigit():
        aluno = conn.execute("SELECT * FROM alunos WHERE id = ?", (int(entrada),)).fetchone()
    if not aluno:
        aluno = conn.execute(
            "SELECT * FROM alunos WHERE LOWER(nome) = LOWER(?)", (entrada.strip(),)
        ).fetchone()
    conn.close()
    return aluno


def historico_aluno(id_aluno):
    conn = get_db()
    aluno = conn.execute("SELECT * FROM alunos WHERE id = ?", (id_aluno,)).fetchone()
    historico = []
    if aluno:
        historico = conn.execute(
            "SELECT * FROM pagamentos WHERE aluno_id = ? ORDER BY id", (id_aluno,)
        ).fetchall()
    conn.close()
    return aluno, historico


def remover_aluno(id_aluno):
    conn = get_db()
    conn.execute("DELETE FROM pagamentos WHERE aluno_id = ?", (id_aluno,))
    conn.execute("DELETE FROM alunos WHERE id = ?", (id_aluno,))
    conn.commit()
    conn.close()


# ===================== ROTAS (cada opção do menu com a sua página) =====================

@app.route("/")
def dashboard():
    alunos = listar_alunos()
    total = len(alunos)
    devedores = len([a for a in alunos if a["valor_pago"] < a["valor_total"]])
    regularizados = total - devedores
    arrecadado = sum(a["valor_pago"] for a in alunos)
    return render_template(
        "dashboard.html",
        total=total,
        devedores=devedores,
        regularizados=regularizados,
        arrecadado=arrecadado,
    )


@app.route("/cadastrar", methods=["GET", "POST"])
def rota_cadastrar():
    if request.method == "POST":
        try:
            id_aluno = int(request.form["id"])
            nome = request.form["nome"]
            valor_total = float(request.form["valor_total"])
        except ValueError:
            flash("Entrada inválida! Verifique os dados digitados.", "erro")
            return redirect(url_for("rota_cadastrar"))

        sucesso, mensagem = cadastrar_aluno(id_aluno, nome, valor_total)
        flash(mensagem, "sucesso" if sucesso else "erro")
        return redirect(url_for("rota_cadastrar"))

    return render_template("cadastrar.html")


@app.route("/pagamento", methods=["GET", "POST"])
def rota_pagamento():
    if request.method == "POST":
        try:
            id_buscado = int(request.form["id"])
            valor = float(request.form["valor"])
        except ValueError:
            flash("Valor ou ID inválido!", "erro")
            return redirect(url_for("rota_pagamento"))

        sucesso, mensagem = registrar_pagamento(id_buscado, valor)
        flash(mensagem, "sucesso" if sucesso else "erro")
        return redirect(url_for("rota_pagamento"))

    return render_template("pagamento.html")


@app.route("/lista")
def rota_lista():
    alunos = listar_alunos()
    return render_template("lista.html", alunos=alunos)


@app.route("/lista/remover/<int:id_aluno>", methods=["POST"])
def rota_remover(id_aluno):
    remover_aluno(id_aluno)
    flash("Aluno removido com sucesso!", "sucesso")
    return redirect(url_for("rota_lista"))


@app.route("/devedores")
def rota_devedores():
    devedores = listar_devedores()
    return render_template("devedores.html", devedores=devedores)


@app.route("/regularizados")
def rota_regularizados():
    regularizados = listar_regularizados()
    return render_template("regularizados.html", regularizados=regularizados)


@app.route("/procurar", methods=["GET", "POST"])
def rota_procurar():
    aluno = None
    buscado = False
    if request.method == "POST":
        entrada = request.form["entrada"].strip()
        aluno = procurar_aluno(entrada)
        buscado = True

    return render_template("procurar.html", aluno=aluno, buscado=buscado)


@app.route("/historico/<int:id_aluno>")
def rota_historico(id_aluno):
    aluno, historico = historico_aluno(id_aluno)
    if not aluno:
        flash("Aluno não cadastrado.", "erro")
        return redirect(url_for("rota_procurar"))
    return render_template("historico.html", aluno=aluno, historico=historico)


if __name__ == "__main__":
    iniciar_db()
    app.run(debug=True, port=5000)
