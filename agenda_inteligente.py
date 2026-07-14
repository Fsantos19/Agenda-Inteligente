import customtkinter as ctk
import time
import threading
import sqlite3

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

class AgendaInteligentePRF(ctk.CTk):
    def __init__(self):
        super().__init__()

        # --- ETAPA 1: INICIALIZAÇÃO DE DADOS ---
        self.title("Agenda Inteligente + Flashcards - PRF")
        self.geometry("1050x700")

        self.db_name = "progresso_estudos.db"
        self.inicializar_banco()

        self.materias = {
            "Língua Portuguesa": {"bloco": "Alfa", "detalhe": "Foco em Interpretação e Sintaxe"},
            "Raciocínio Lógico": {"bloco": "Alfa", "detalhe": "Foco em Lógica de Proposições"},
            "Direito Constitucional": {"bloco": "Bravo", "detalhe": "Foco em Direitos Individuais e Art. 144"},
            "Direito Administrativo": {"bloco": "Bravo", "detalhe": "Foco em Atos e Licitações"},
            "Administração Pública": {"bloco": "Charlie", "detalhe": "Foco em Gestão de Processos"},
            "Arquivologia": {"bloco": "Charlie", "detalhe": "Foco em Gestão de Documentos"},
        }
        
        self.tempo_pomodoro = 25 * 60
        self.pomodoro_rodando = False

        self.tempo_estudado = self.carregar_tempo_banco()
        self.cronometro_rodando = False
        
        self.check_vars = {}
        self.flashcards_sessao = []
        self.card_atual_index = 0

        # --- ETAPA 2: CONSTRUÇÃO DA INTERFACE ---
        self.criar_interface()

        # --- ETAPA 3: CARGA DE DADOS ---
        self.carregar_progresso_checkboxes()
        self.sugerir_proxima_materia_inteligente()
        self.atualizar_lista_flashcards_ui()

    # ================= OPERAÇÕES DO BANCO DE DADOS =================
    def inicializar_banco(self):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS progresso_materias (
                materia TEXT PRIMARY KEY,
                concluida INTEGER
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS configuracoes (
                chave TEXT PRIMARY KEY,
                valor TEXT
            )
        ''')
        # NOVA TABELA: Armazenamento dos Flashcards
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS flashcards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pergunta TEXT,
                resposta TEXT
            )
        ''')
        conn.commit()
        conn.close()

    def salvar_materia_banco(self, materia, concluida):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('INSERT OR REPLACE INTO progresso_materias (materia, concluida) VALUES (?, ?)', (materia, 1 if concluida else 0))
        conn.commit()
        conn.close()

    def carregar_progresso_checkboxes(self):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('SELECT materia, concluida FROM progresso_materias')
        registros = cursor.fetchall()
        conn.close()
        status_materias = {materia: concluida for materia, concluida in registros}
        for materia, var in self.check_vars.items():
            if materia in status_materias and status_materias[materia] == 1:
                var.set(True)

    def salvar_tempo_banco(self):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO configuracoes (chave, valor) VALUES ('tempo_estudado', ?)", (str(self.tempo_estudado),))
        conn.commit()
        conn.close()

    def carregar_tempo_banco(self):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("SELECT valor FROM configuracoes WHERE chave = 'tempo_estudado'")
        row = cursor.fetchone()
        conn.close()
        # CORREÇÃO AQUI: Extrai o elemento [0] da tupla antes de converter para inteiro
        return int(row[0]) if row else 0


    def inserir_flashcard_banco(self, pergunta, resposta):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('INSERT INTO flashcards (pergunta, resposta) VALUES (?, ?)', (pergunta, resposta))
        conn.commit()
        conn.close()

    def buscar_flashcards_banco(self):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('SELECT pergunta, resposta FROM flashcards')
        rows = cursor.fetchall()
        conn.close()
        return rows

    # ================= CONSTRUÇÃO DA INTERFACE =================
    def criar_interface(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=4)
        self.grid_rowconfigure(0, weight=1)

        # --- SIDEBAR ---
        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        lbl_titulo = ctk.CTkLabel(self.sidebar, text="PRF Admin 🚀", font=ctk.CTkFont(size=22, weight="bold"))
        lbl_titulo.pack(pady=20, padx=10)

        lbl_sugestao_tit = ctk.CTkLabel(self.sidebar, text="Próximo Bloco Sugerido:", font=ctk.CTkFont(size=14, weight="bold"))
        lbl_sugestao_tit.pack(pady=(10, 0))
        
        self.lbl_sugestao = ctk.CTkLabel(self.sidebar, text="Calculando...", text_color="#1f538d", font=ctk.CTkFont(size=14, weight="bold"), wraplength=220)
        self.lbl_sugestao.pack(pady=10)

        btn_proxima = ctk.CTkButton(self.sidebar, text="Atualizar Sugestão", command=self.sugerir_proxima_materia_inteligente)
        btn_proxima.pack(pady=15, padx=20)

        self.frame_pomodoro = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.frame_pomodoro.pack(side="bottom", pady=20, padx=10, fill="x")

        lbl_pomo_tit = ctk.CTkLabel(self.frame_pomodoro, text="🍅 Ciclo Pomodoro", font=ctk.CTkFont(size=12, weight="bold"))
        lbl_pomo_tit.pack()

        self.lbl_timer = ctk.CTkLabel(self.frame_pomodoro, text="25:00", font=ctk.CTkFont(size=28, weight="bold"))
        self.lbl_timer.pack(pady=5)

        self.btn_timer = ctk.CTkButton(self.frame_pomodoro, text="Iniciar Bloco", fg_color="#2fa572", hover_color="#107c41", command=self.alternar_pomodoro)
        self.btn_timer.pack(pady=5, fill="x")

        # --- CONTAINER DIREITO (SISTEMA DE ABAS) ---
        self.tabview = ctk.CTkTabview(self)
        self.tabview.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        
        self.tabview.add("Painel de Estudos")
        self.tabview.add("Meus Flashcards")

        # Configuração da Aba 1: Painel de Estudos
        self.tabview.tab("Painel de Estudos").grid_columnconfigure(0, weight=1)
        self.tabview.tab("Painel de Estudos").grid_rowconfigure(1, weight=1)

        self.frame_cronometro = ctk.CTkFrame(self.tabview.tab("Painel de Estudos"), height=100)
        self.frame_cronometro.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        
        lbl_cron_tit = ctk.CTkLabel(self.frame_cronometro, text="Tempo Total Estudado Acumulado", font=ctk.CTkFont(size=14, weight="bold"))
        lbl_cron_tit.pack(pady=(10, 2))

        horas, resto = divmod(self.tempo_estudado, 3600)
        minutos, segundos = divmod(resto, 60)
        self.lbl_tempo_total = ctk.CTkLabel(self.frame_cronometro, text=f"{horas:02d}:{minutos:02d}:{segundos:02d}", font=ctk.CTkFont(size=32, weight="bold", family="Courier"))
        self.lbl_tempo_total.pack()

        self.frame_botoes_cron = ctk.CTkFrame(self.frame_cronometro, fg_color="transparent")
        self.frame_botoes_cron.pack(pady=10)

        self.btn_cron_play = ctk.CTkButton(self.frame_botoes_cron, text="Play ▶", width=80, fg_color="#1f538d", command=self.alternar_cronometro)
        self.btn_cron_play.grid(row=0, column=0, padx=5)

        self.btn_cron_reset = ctk.CTkButton(self.frame_botoes_cron, text="Zerar 🔄", width=80, fg_color="gray", command=self.zerar_cronometro)
        self.btn_cron_reset.grid(row=0, column=1, padx=5)

        self.painel_principal = ctk.CTkScrollableFrame(self.tabview.tab("Painel de Estudos"), label_text="Checklist de Conteúdo do Edital")
        self.painel_principal.grid(row=1, column=0, sticky="nsew")

        for materia, infos in self.materias.items():
            frame_materia = ctk.CTkFrame(self.painel_principal)
            frame_materia.pack(fill="x", pady=5, padx=5)
            var = ctk.BooleanVar()
            self.check_vars[materia] = var
            chk = ctk.CTkCheckBox(frame_materia, text=f"[{infos['bloco']}] {materia}", variable=var, font=ctk.CTkFont(size=14, weight="bold"), command=lambda m=materia, v=var: self.marcar_materia_evento(m, v))
            chk.pack(side="left", padx=10, pady=10)
            lbl_detalhe = ctk.CTkLabel(frame_materia, text=infos['detalhe'], font=ctk.CTkFont(size=11), text_color="gray")
            lbl_detalhe.pack(side="right", padx=10)

        # Configuração da Aba 2: Sistema de Flashcards
        self.tabview.tab("Meus Flashcards").grid_columnconfigure(0, weight=1)
        self.tabview.tab("Meus Flashcards").grid_columnconfigure(1, weight=1)
        self.tabview.tab("Meus Flashcards").grid_rowconfigure(0, weight=1)

        # Lado Esquerdo: Cadastro de Cards
        frame_cadastro = ctk.CTkFrame(self.tabview.tab("Meus Flashcards"))
        frame_cadastro.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        lbl_cad_tit = ctk.CTkLabel(frame_cadastro, text="📝 Cadastrar Novo Flashcard", font=ctk.CTkFont(size=16, weight="bold"))
        lbl_cad_tit.pack(pady=10)

        self.txt_pergunta = ctk.CTkTextbox(frame_cadastro, height=120, activate_scrollbars=True)
        self.txt_pergunta.pack(fill="x", padx=15, pady=5)
        self.txt_pergunta.insert("0.0", "Escreva a pergunta aqui...")

        self.txt_resposta = ctk.CTkTextbox(frame_cadastro, height=120, activate_scrollbars=True)
        self.txt_resposta.pack(fill="x", padx=15, pady=5)
        self.txt_resposta.insert("0.0", "Escreva a resposta oculta aqui...")

        # O botão de salvar e o player do lado direito ficam dentro do método criar_interface
        btn_salvar_card = ctk.CTkButton(frame_cadastro, text="Salvar Card no Banco 💾", fg_color="#2fa572", hover_color="#107c41", command=self.adicionar_flashcard_evento)
        btn_salvar_card.pack(pady=15, padx=15, fill="x")

        # Lado Direito: Player de Revisão Ativa
        self.frame_player = ctk.CTkFrame(self.tabview.tab("Meus Flashcards"))
        self.frame_player.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)

        lbl_rev_tit = ctk.CTkLabel(self.frame_player, text="🧠 Modo de Revisão Ativa", font=ctk.CTkFont(size=16, weight="bold"))
        lbl_rev_tit.pack(pady=10)

        # Caixa do Card Visual
        self.box_card = ctk.CTkFrame(self.frame_player, fg_color="#1f538d", height=200, corner_radius=10)
        self.box_card.pack(fill="x", padx=20, pady=10)
        self.box_card.pack_propagate(False)

        self.lbl_conteudo_card = ctk.CTkLabel(self.box_card, text="Clique em 'Iniciar Sessão' para revisar seus cards.", font=ctk.CTkFont(size=14, weight="bold"), text_color="white", wraplength=300)
        self.lbl_conteudo_card.pack(expand=True, padx=15, pady=15)

        # Botões do Player
        self.btn_acao_card = ctk.CTkButton(self.frame_player, text="Iniciar Sessão 🚀", command=self.gerenciar_player_flashcards)
        self.btn_acao_card.pack(pady=10, padx=20, fill="x")

        self.frame_feedback_botoes = ctk.CTkFrame(self.frame_player, fg_color="transparent")

    # ================= LÓGICA DE PROGRESSÃO =================
    def marcar_materia_evento(self, materia, var):
        self.salvar_materia_banco(materia, var.get())
        self.sugerir_proxima_materia_inteligente()

    def sugerir_proxima_materia_inteligente(self):
        contagem_blocos = {"Alfa": {"total": 0, "concluido": 0}, "Bravo": {"total": 0, "concluido": 0}, "Charlie": {"total": 0, "concluido": 0}}
        materias_pendentes_por_bloco = {"Alfa": [], "Bravo": [], "Charlie": []}
        
        for materia, infos in self.materias.items():
            bloco = infos["bloco"]
            contagem_blocos[bloco]["total"] += 1
            if self.check_vars[materia].get():
                contagem_blocos[bloco]["concluido"] += 1
            else:
                materias_pendentes_por_bloco[bloco].append(materia)
                
        bloco_menos_estudado, menor_percentual = None, 1.01
        for bloco, dados in contagem_blocos.items():
            percentual = dados["concluido"] / dados["total"]
            if percentual < menor_percentual and materias_pendentes_por_bloco[bloco]:
                menor_percentual, bloco_menos_estudado = percentual, bloco
                
        if bloco_menos_estudado:
            self.lbl_sugestao.configure(text=f"Bloco {bloco_menos_estudado}\n👉 {materias_pendentes_por_bloco[bloco_menos_estudado]}")
        else:
            self.lbl_sugestao.configure(text="Edital Fechado! 🎉\nParabéns!")

    # ================= LÓGICA DO SISTEMA DE FLASHCARDS =================
    def adicionar_flashcard_evento(self):
        p = self.txt_pergunta.get("0.0", "end-1c").strip()
        r = self.txt_resposta.get("0.0", "end-1c").strip()
        if p and r and "Escreva" not in p:
            self.inserir_flashcard_banco(p, r)
            self.txt_pergunta.delete("0.0", "end")
            self.txt_resposta.delete("0.0", "end")
            self.atualizar_lista_flashcards_ui()

    def atualizar_lista_flashcards_ui(self):
        self.flashcards_sessao = self.buscar_flashcards_banco()

    def gerenciar_player_flashcards(self):
        if not self.flashcards_sessao:
            self.lbl_conteudo_card.configure(text="Nenhum card cadastrado ainda.\nAdicione um card ao lado esquerdo!")
            return
            
        if self.btn_acao_card.cget("text") == "Iniciar Sessão 🚀" or self.btn_acao_card.cget("text") == "Próximo Card ➔":
            # Mostra a Pergunta
            pergunta_atual = self.flashcards_sessao[self.card_atual_index][0]
            self.lbl_conteudo_card.configure(text=f"PERGUNTA:\n\n{pergunta_atual}")
            self.box_card.configure(fg_color="#1f538d") # Azul para perguntas
            self.btn_acao_card.configure(text="Revelar Resposta 👀", fg_color="#e67e22")
            
        elif self.btn_acao_card.cget("text") == "Revelar Resposta 👀":
            # Mostra a Resposta
            resposta_atual = self.flashcards_sessao[self.card_atual_index][1]
            self.lbl_conteudo_card.configure(text=f"RESPOSTA:\n\n{resposta_atual}")
            self.box_card.configure(fg_color="#27ae60") # Verde para respostas
            
            # Prepara a transição para o próximo índice
            self.card_atual_index += 1
            if self.card_atual_index >= len(self.flashcards_sessao):
                self.card_atual_index = 0 # Reinicia o ciclo ao finalizar os cards
                self.btn_acao_card.configure(text="Iniciar Sessão 🚀", fg_color="#1f538d")
            else:
                self.btn_acao_card.configure(text="Próximo Card ➔", fg_color="#2fa572")

    # ================= LÓGICA DOS CRONÔMETROS =================
    def alternar_cronometro(self):
        if self.cronometro_rodando:
            self.cronometro_rodando = False
            self.btn_cron_play.configure(text="Play ▶", fg_color="#1f538d")
            self.salvar_tempo_banco()
        else:
            self.cronometro_rodando = True
            self.btn_cron_play.configure(text="Pause ⏸", fg_color="#dc3545")
            threading.Thread(target=self.atualizar_cronometro, daemon=True).start()

    def atualizar_cronometro(self):
        contador_salvamento = 0
        while self.cronometro_rodando:
            time.sleep(1)
            if self.cronometro_rodando:
                self.tempo_estudado += 1
                contador_salvamento += 1
                horas, resto = divmod(self.tempo_estudado, 3600)
                minutos, segundos = divmod(resto, 60)
                self.lbl_tempo_total.configure(text=f"{horas:02d}:{minutos:02d}:{segundos:02d}")
                if contador_salvamento >= 10:
                    self.salvar_tempo_banco()
                    contador_salvamento = 0

    def zerar_cronometro(self):
        self.cronometro_rodando = False
        self.tempo_estudado = 0
        self.salvar_tempo_banco()
        self.lbl_tempo_total.configure(text="00:00:00")
        self.btn_cron_play.configure(text="Play ▶", fg_color="#1f538d")

    def alternar_pomodoro(self):
        if self.pomodoro_rodando:
            self.pomodoro_rodando = False
            self.btn_timer.configure(text="Iniciar Bloco", fg_color="#2fa572")
        else:
            self.pomodoro_rodando = True
            self.btn_timer.configure(text="Pausar Bloco", fg_color="#dc3545")
            threading.Thread(target=self.atualizar_pomodoro, daemon=True).start()

    def atualizar_pomodoro(self):
        while self.tempo_pomodoro > 0 and self.pomodoro_rodando:
            mins, secs = divmod(self.tempo_pomodoro, 60)
            self.lbl_timer.configure(text=f"{mins:02d}:{secs:02d}")
            time.sleep(1)
            self.tempo_pomodoro -= 1
        if self.tempo_pomodoro == 0:
            self.lbl_timer.configure(text="00:00")
            self.btn_timer.configure(text="Concluído!", state="disabled")


# ================= FUNÇÕES EXTERNAS (SEM TABULAÇÃO) =================
def fechar_aplicativo(app_instance):
    app_instance.salvar_tempo_banco()
    app_instance.destroy()


# ================= EXECUÇÃO DO SISTEMA =================
if __name__ == "__main__":
    app = AgendaInteligentePRF()
    app.protocol("WM_DELETE_WINDOW", lambda: fechar_aplicativo(app))
    app.mainloop()
