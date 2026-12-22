# -*- coding: utf-8 -*-
"""
Sistema de Gestão - Locação de Materiais para Festas e Eventos
Windows 10/11 | Python 3.10+
"""
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from datetime import date, datetime
import os
import sys
import shutil

APP_DIR = Path.home() / "SistemaGestaoFestas"
APP_DIR.mkdir(exist_ok=True)
DB_PATH = APP_DIR / "gestao_festas.db"
PDF_DIR = APP_DIR / "Contratos PDF"
PDF_DIR.mkdir(exist_ok=True)

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS clientes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL, documento TEXT, telefone TEXT, email TEXT,
            endereco TEXT, observacoes TEXT
        );
        CREATE TABLE IF NOT EXISTS itens(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT, nome TEXT NOT NULL, categoria TEXT,
            quantidade INTEGER NOT NULL DEFAULT 1,
            valor REAL NOT NULL DEFAULT 0, observacoes TEXT, foto TEXT
        );
        CREATE TABLE IF NOT EXISTS contratos(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NOT NULL, data_evento TEXT NOT NULL,
            retirada TEXT, devolucao TEXT, endereco_evento TEXT,
            valor_total REAL NOT NULL DEFAULT 0, sinal REAL NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Ativo', observacoes TEXT,
            criado_em TEXT NOT NULL,
            FOREIGN KEY(cliente_id) REFERENCES clientes(id)
        );
        CREATE TABLE IF NOT EXISTS contrato_itens(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contrato_id INTEGER NOT NULL, item_id INTEGER,
            descricao TEXT NOT NULL, quantidade INTEGER NOT NULL,
            valor_unit REAL NOT NULL,
            FOREIGN KEY(contrato_id) REFERENCES contratos(id) ON DELETE CASCADE,
            FOREIGN KEY(item_id) REFERENCES itens(id)
        );
        CREATE TABLE IF NOT EXISTS configuracoes(
            chave TEXT PRIMARY KEY, valor TEXT
        );
        CREATE TABLE IF NOT EXISTS agenda(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contrato_id INTEGER, tipo TEXT NOT NULL, data TEXT NOT NULL,
            horario TEXT, endereco TEXT, status TEXT DEFAULT 'Pendente',
            observacoes TEXT,
            FOREIGN KEY(contrato_id) REFERENCES contratos(id) ON DELETE SET NULL
        );
        """)
        cols = [r[1] for r in con.execute("PRAGMA table_info(itens)").fetchall()]
        if "foto" not in cols:
            con.execute("ALTER TABLE itens ADD COLUMN foto TEXT")
init_db()

def money(v):
    try: return f"R$ {float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except: return "R$ 0,00"

def parse_money(s):
    s = str(s).strip().replace("R$", "").replace(" ", "")
    if "," in s: s = s.replace(".", "").replace(",", ".")
    return float(s or 0)

def tree(parent, columns, headings, widths=None, height=12):
    frame = ttk.Frame(parent)
    tv = ttk.Treeview(frame, columns=columns, show="headings", height=height)
    for i, (col, head) in enumerate(zip(columns, headings)):
        tv.heading(col, text=head)
        tv.column(col, width=(widths[i] if widths else 120), anchor="w")
    sy = ttk.Scrollbar(frame, orient="vertical", command=tv.yview)
    sx = ttk.Scrollbar(frame, orient="horizontal", command=tv.xview)
    tv.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
    tv.grid(row=0, column=0, sticky="nsew")
    sy.grid(row=0, column=1, sticky="ns")
    sx.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1); frame.columnconfigure(0, weight=1)
    return frame, tv

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistema de Gestão | Festas e Eventos")
        self.geometry("1180x760")
        self.minsize(980, 640)
        self.configure(bg="#f4f5f7")
        self.style = ttk.Style(self)
        try: self.style.theme_use("clam")
        except: pass
        self.style.configure("TFrame", background="#f4f5f7")
        self.style.configure("TLabel", background="#f4f5f7", foreground="#20242b", font=("Segoe UI", 10))
        self.style.configure("Title.TLabel", font=("Segoe UI", 19, "bold"))
        self.style.configure("Sub.TLabel", font=("Segoe UI", 10), foreground="#68717d")
        self.style.configure("TButton", font=("Segoe UI", 9), padding=7)
        self.style.configure("Accent.TButton", background="#263b58", foreground="white")
        self.style.configure("Treeview", font=("Segoe UI", 9), rowheight=29)
        self.style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        self._build()
        self.auto_backup()
        self.refresh_all()

    def _build(self):
        top = tk.Frame(self, bg="#263b58", height=76)
        top.pack(fill="x")
        tk.Label(top, text="GESTÃO DE FESTAS", bg="#263b58", fg="white",
                 font=("Segoe UI", 17, "bold")).pack(side="left", padx=24, pady=18)
        tk.Label(top, text="Locação • Acervo • Clientes • Contratos", bg="#263b58",
                 fg="#d9e1ec", font=("Segoe UI", 9)).pack(side="left", padx=8, pady=25)
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=18, pady=16)
        self.dashboard = ttk.Frame(self.tabs, padding=18)
        self.acervo = ttk.Frame(self.tabs, padding=18)
        self.clientes = ttk.Frame(self.tabs, padding=18)
        self.contratos = ttk.Frame(self.tabs, padding=18)
        self.agenda = ttk.Frame(self.tabs, padding=18)
        self.settings = ttk.Frame(self.tabs, padding=18)
        for f, n in [(self.dashboard,"Visão geral"),(self.acervo,"Acervo"),(self.clientes,"Clientes"),
                     (self.contratos,"Contratos"),(self.agenda,"Agenda"),(self.settings,"Configurações")]:
            self.tabs.add(f, text=n)
        self.build_dashboard(); self.build_acervo(); self.build_clientes()
        self.build_contratos(); self.build_agenda(); self.build_settings()
        with db() as c: cfg={r["chave"]:r["valor"] for r in c.execute("SELECT chave,valor FROM configuracoes").fetchall()}
        for k,v in self.cfg_vars.items():v.set(cfg.get(k,""))
        self.clause_text.insert("1.0",cfg.get("clausulas",""))
        footer = ttk.Label(self, text=f"Dados armazenados localmente em: {APP_DIR}", style="Sub.TLabel")
        footer.pack(anchor="w", padx=22, pady=(0,8))

    def heading(self, parent, title, sub):
        ttk.Label(parent, text=title, style="Title.TLabel").pack(anchor="w")
        ttk.Label(parent, text=sub, style="Sub.TLabel").pack(anchor="w", pady=(3,14))

    def build_dashboard(self):
        self.heading(self.dashboard, "Visão geral", "Resumo da operação e próximos compromissos.")
        self.stats = ttk.Frame(self.dashboard); self.stats.pack(fill="x", pady=5)
        self.stat_labels = {}
        for key, label in [("clientes","Clientes cadastrados"),("itens","Itens no acervo"),
                           ("contratos","Contratos ativos"),("agenda","Entregas/retiradas pendentes")]:
            card = tk.Frame(self.stats, bg="white", highlightbackground="#e1e5eb", highlightthickness=1)
            card.pack(side="left", fill="both", expand=True, padx=(0,10), ipady=13)
            tk.Label(card, text=label, bg="white", fg="#697586", font=("Segoe UI",9)).pack(anchor="w", padx=14)
            val = tk.Label(card, text="0", bg="white", fg="#263b58", font=("Segoe UI",22,"bold"))
            val.pack(anchor="w", padx=14, pady=(5,0)); self.stat_labels[key] = val
        ttk.Label(self.dashboard, text="Próximos compromissos", font=("Segoe UI",12,"bold")).pack(anchor="w", pady=(25,8))
        fr, self.dash_tree = tree(self.dashboard, ("data","tipo","horario","endereco","status"),
                                  ("Data","Compromisso","Horário","Endereço","Status"), [110,160,90,470,120], 10)
        fr.pack(fill="both", expand=True)

    def build_acervo(self):
        self.heading(self.acervo, "Acervo", "Cadastre os materiais, quantidades e valores de locação.")
        form = ttk.LabelFrame(self.acervo, text="Dados do item", padding=10); form.pack(fill="x")
        self.item_edit_id = None
        self.item_vars = {k:tk.StringVar() for k in ["codigo","nome","categoria","quantidade","valor","obs","foto"]}
        fields = [("Código","codigo"),("Nome do material *","nome"),("Categoria","categoria"),
                  ("Quantidade total","quantidade"),("Valor de locação (R$)","valor"),("Observações","obs"),("Foto do material","foto")]
        for i,(lab,key) in enumerate(fields):
            col=i%3; row=i//3
            ttk.Label(form,text=lab).grid(row=row*2,column=col,sticky="w",padx=6,pady=(2,0))
            ttk.Entry(form,textvariable=self.item_vars[key],width=34).grid(row=row*2+1,column=col,sticky="ew",padx=6,pady=(0,6))
        for c in range(3): form.columnconfigure(c,weight=1)
        bar=ttk.Frame(self.acervo); bar.pack(fill="x",pady=9)
        ttk.Button(bar,text="Salvar item",command=self.save_item,style="Accent.TButton").pack(side="left")
        ttk.Button(bar,text="Limpar",command=lambda:self.clear_vars(self.item_vars)).pack(side="left",padx=6)
        ttk.Button(bar,text="Carregar foto",command=self.choose_item_photo).pack(side="left",padx=6)
        ttk.Button(bar,text="Editar selecionado",command=self.edit_item).pack(side="left",padx=6)
        ttk.Button(bar,text="Excluir selecionado",command=self.delete_item).pack(side="left")
        fr,self.item_tree=tree(self.acervo,("id","codigo","nome","categoria","qtd","valor","foto"),
             ("ID","Código","Material","Categoria","Quantidade","Valor locação","Foto"),[45,100,220,130,80,120,220],13)
        fr.pack(fill="both",expand=True)

    def build_clientes(self):
        self.heading(self.clientes,"Clientes","Mantenha os dados de contato e endereço dos contratantes.")
        form=ttk.LabelFrame(self.clientes,text="Cadastro de cliente",padding=10); form.pack(fill="x")
        self.client_edit_id=None
        self.client_vars={k:tk.StringVar() for k in ["nome","documento","telefone","email","endereco","obs"]}
        fields=[("Nome / Razão social *","nome"),("CPF / CNPJ","documento"),("Telefone / WhatsApp","telefone"),
                ("E-mail","email"),("Endereço","endereco"),("Observações","obs"),("Foto do material","foto")]
        for i,(lab,key) in enumerate(fields):
            col=i%3; row=i//3
            ttk.Label(form,text=lab).grid(row=row*2,column=col,sticky="w",padx=6)
            ttk.Entry(form,textvariable=self.client_vars[key],width=35).grid(row=row*2+1,column=col,sticky="ew",padx=6,pady=(0,6))
        for c in range(3):form.columnconfigure(c,weight=1)
        bar=ttk.Frame(self.clientes);bar.pack(fill="x",pady=9)
        ttk.Button(bar,text="Salvar cliente",command=self.save_client,style="Accent.TButton").pack(side="left")
        ttk.Button(bar,text="Limpar",command=lambda:self.clear_vars(self.client_vars)).pack(side="left",padx=6)
        ttk.Button(bar,text="Editar selecionado",command=self.edit_client).pack(side="left",padx=6)
        ttk.Button(bar,text="Excluir selecionado",command=self.delete_client).pack(side="left")
        fr,self.client_tree=tree(self.clientes,("id","nome","documento","telefone","email","endereco"),
             ("ID","Cliente","CPF/CNPJ","Telefone","E-mail","Endereço"),[45,210,130,140,190,300],12)
        fr.pack(fill="both",expand=True)

    def build_contratos(self):
        self.heading(self.contratos,"Contratos","Crie uma locação, selecione os materiais e gere o contrato em PDF.")
        form=ttk.LabelFrame(self.contratos,text="Novo contrato",padding=10);form.pack(fill="x")
        self.co_client=tk.StringVar(); self.co_event=tk.StringVar(value=date.today().isoformat())
        self.co_ret=tk.StringVar(); self.co_dev=tk.StringVar(); self.co_addr=tk.StringVar()
        self.co_total=tk.StringVar(value="0,00"); self.co_sinal=tk.StringVar(value="0,00")
        self.co_obs=tk.StringVar(); self.co_item=tk.StringVar(); self.co_qty=tk.StringVar(value="1")
        self.co_unit=tk.StringVar(value="0,00")
        labels=[("Cliente *",self.co_client),("Data do evento (AAAA-MM-DD) *",self.co_event),
                ("Retirada (AAAA-MM-DD)",self.co_ret),("Devolução (AAAA-MM-DD)",self.co_dev),
                ("Endereço do evento",self.co_addr),("Valor total (R$)",self.co_total),
                ("Sinal / entrada (R$)",self.co_sinal),("Observações",self.co_obs)]
        self.client_combo=ttk.Combobox(form,textvariable=self.co_client,state="readonly",width=34)
        for i,(lab,var) in enumerate(labels):
            col=i%4;row=i//4
            ttk.Label(form,text=lab).grid(row=row*2,column=col,sticky="w",padx=5)
            if i==0: w=self.client_combo
            else: w=ttk.Entry(form,textvariable=var,width=26)
            w.grid(row=row*2+1,column=col,sticky="ew",padx=5,pady=(0,5))
        for c in range(4):form.columnconfigure(c,weight=1)
        add=ttk.LabelFrame(self.contratos,text="Materiais do contrato",padding=8);add.pack(fill="x",pady=8)
        self.item_combo=ttk.Combobox(add,textvariable=self.co_item,state="readonly",width=40)
        ttk.Label(add,text="Material").pack(side="left",padx=4);self.item_combo.pack(side="left",padx=4)
        ttk.Label(add,text="Qtd.").pack(side="left",padx=4);ttk.Entry(add,textvariable=self.co_qty,width=6).pack(side="left")
        ttk.Label(add,text="Valor unit. R$").pack(side="left",padx=4);ttk.Entry(add,textvariable=self.co_unit,width=12).pack(side="left")
        ttk.Button(add,text="Adicionar material",command=self.add_contract_item).pack(side="left",padx=8)
        fr,self.co_tree=tree(self.contratos,("nome","qtd","unit","subtotal"),
             ("Material","Quantidade","Valor unitário","Subtotal"),[420,110,150,150],5)
        fr.pack(fill="x")
        self.contract_lines=[]
        bar=ttk.Frame(self.contratos);bar.pack(fill="x",pady=9)
        ttk.Button(bar,text="Salvar contrato e gerar PDF",command=self.save_contract,style="Accent.TButton").pack(side="left")
        ttk.Button(bar,text="Limpar formulário",command=self.clear_contract).pack(side="left",padx=6)
        ttk.Label(bar,text="Contratos salvos:",font=("Segoe UI",9,"bold")).pack(side="left",padx=(20,5))
        fr2,self.contract_tree=tree(self.contratos,("id","cliente","evento","total","status"),
            ("Nº","Cliente","Data do evento","Valor total","Status"),[55,300,150,140,110],6)
        fr2.pack(fill="both",expand=True,pady=(4,0))
        actions=ttk.Frame(self.contratos);actions.pack(fill="x",pady=5)
        ttk.Button(actions,text="Abrir PDF do selecionado",command=self.open_contract_pdf).pack(side="left")
        ttk.Button(actions,text="Marcar como concluído",command=self.finish_contract).pack(side="left",padx=6)
        ttk.Button(actions,text="Gerar recibo PDF",command=self.generate_receipt).pack(side="left",padx=6)

    def build_settings(self):
        self.heading(self.settings,"Configurações da empresa","Personalize os dados exibidos nos contratos e recibos.")
        form=ttk.LabelFrame(self.settings,text="Identificação e cláusulas",padding=12);form.pack(fill="x")
        self.cfg_vars={k:tk.StringVar() for k in ["empresa","logo","clausulas"]}
        for i,(label,key) in enumerate([("Nome da empresa / locador","empresa"),("Caminho do logotipo","logo"),("Cláusulas e condições do contrato","clausulas")]):
            ttk.Label(form,text=label).grid(row=i*2,column=0,sticky="w",pady=(4,0))
            if key=="clausulas":
                self.clause_text=tk.Text(form,height=8,width=90,font=("Segoe UI",9),wrap="word")
                self.clause_text.grid(row=i*2+1,column=0,sticky="ew",pady=5)
            else:
                ttk.Entry(form,textvariable=self.cfg_vars[key],width=85).grid(row=i*2+1,column=0,sticky="ew",pady=5)
        ttk.Button(form,text="Escolher logotipo",command=self.choose_logo).grid(row=3,column=1,padx=8)
        ttk.Button(self.settings,text="Salvar configurações",command=self.save_settings,style="Accent.TButton").pack(anchor="w",pady=12)
        ttk.Label(self.settings,text=f"Backup automático diário: {APP_DIR / 'Backups'}",style="Sub.TLabel").pack(anchor="w",pady=8)

    def choose_logo(self):
        path=filedialog.askopenfilename(title="Escolher logotipo",filetypes=[("Imagens","*.png *.jpg *.jpeg")])
        if path:self.cfg_vars["logo"].set(path)

    def save_settings(self):
        vals={k:v.get() for k,v in self.cfg_vars.items()}
        vals["clausulas"]=self.clause_text.get("1.0","end").strip()
        with db() as c:
            for k,v in vals.items():c.execute("INSERT INTO configuracoes(chave,valor) VALUES(?,?) ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",(k,v))
        messagebox.showinfo("Configurações","Dados da empresa e cláusulas salvos.")

    def auto_backup(self):
        backup_dir=APP_DIR/"Backups";backup_dir.mkdir(exist_ok=True)
        target=backup_dir/f"gestao_festas_{date.today().isoformat()}.db"
        if DB_PATH.exists() and not target.exists():
            try:shutil.copy2(DB_PATH,target)
            except:pass

    def build_agenda(self):
        self.heading(self.agenda,"Agenda de entregas e retiradas","Registre entregas, retiradas e acompanhe o andamento.")
        form=ttk.LabelFrame(self.agenda,text="Novo compromisso",padding=10);form.pack(fill="x")
        self.ag_vars={k:tk.StringVar() for k in ["tipo","data","horario","endereco","obs"]}
        self.ag_vars["tipo"].set("Entrega");self.ag_vars["data"].set(date.today().isoformat())
        fields=[("Tipo","tipo"),("Data (AAAA-MM-DD) *","data"),("Horário","horario"),("Endereço","endereco"),("Observações","obs"),("Foto do material","foto")]
        for i,(lab,key) in enumerate(fields):
            ttk.Label(form,text=lab).grid(row=0,column=i,sticky="w",padx=5)
            if key=="tipo": w=ttk.Combobox(form,textvariable=self.ag_vars[key],values=["Entrega","Retirada","Montagem","Desmontagem"],state="readonly",width=18)
            else:w=ttk.Entry(form,textvariable=self.ag_vars[key],width=27)
            w.grid(row=1,column=i,sticky="ew",padx=5,pady=4)
            form.columnconfigure(i,weight=1)
        bar=ttk.Frame(self.agenda);bar.pack(fill="x",pady=9)
        ttk.Button(bar,text="Adicionar à agenda",command=self.save_agenda,style="Accent.TButton").pack(side="left")
        ttk.Button(bar,text="Concluir selecionado",command=self.finish_agenda).pack(side="left",padx=6)
        ttk.Button(bar,text="Excluir selecionado",command=self.delete_agenda).pack(side="left")
        fr,self.ag_tree=tree(self.agenda,("id","data","tipo","horario","endereco","status","obs"),
            ("ID","Data","Compromisso","Horário","Endereço","Status","Observações"),[45,110,130,90,300,110,230],15)
        fr.pack(fill="both",expand=True)

    def clear_vars(self, vars_):
        for v in vars_.values():v.set("")

    def refresh_all(self):
        self.refresh_items();self.refresh_clients();self.refresh_contracts();self.refresh_agenda();self.refresh_dashboard();self.refresh_combos()

    def refresh_items(self):
        self.item_tree.delete(*self.item_tree.get_children())
        with db() as c: rows=c.execute("SELECT * FROM itens ORDER BY nome").fetchall()
        for r in rows:self.item_tree.insert("","end",values=(r["id"],r["codigo"],r["nome"],r["categoria"],r["quantidade"],money(r["valor"]),r["foto"] or ""))

    def refresh_clients(self):
        self.client_tree.delete(*self.client_tree.get_children())
        with db() as c: rows=c.execute("SELECT * FROM clientes ORDER BY nome").fetchall()
        for r in rows:self.client_tree.insert("","end",values=(r["id"],r["nome"],r["documento"],r["telefone"],r["email"],r["endereco"]))

    def refresh_contracts(self):
        self.contract_tree.delete(*self.contract_tree.get_children())
        with db() as c: rows=c.execute("SELECT co.*,cl.nome cliente FROM contratos co JOIN clientes cl ON cl.id=co.cliente_id ORDER BY co.id DESC").fetchall()
        for r in rows:self.contract_tree.insert("","end",values=(r["id"],r["cliente"],r["data_evento"],money(r["valor_total"]),r["status"]))

    def refresh_agenda(self):
        self.ag_tree.delete(*self.ag_tree.get_children())
        with db() as c: rows=c.execute("SELECT * FROM agenda ORDER BY data,horario").fetchall()
        for r in rows:self.ag_tree.insert("","end",values=(r["id"],r["data"],r["tipo"],r["horario"],r["endereco"],r["status"],r["observacoes"]))

    def refresh_dashboard(self):
        with db() as c:
            counts={"clientes":c.execute("SELECT COUNT(*) FROM clientes").fetchone()[0],
                    "itens":c.execute("SELECT COALESCE(SUM(quantidade),0) FROM itens").fetchone()[0],
                    "contratos":c.execute("SELECT COUNT(*) FROM contratos WHERE status='Ativo'").fetchone()[0],
                    "agenda":c.execute("SELECT COUNT(*) FROM agenda WHERE status='Pendente'").fetchone()[0]}
            rows=c.execute("SELECT * FROM agenda WHERE status='Pendente' ORDER BY data,horario LIMIT 12").fetchall()
        for k,v in counts.items():self.stat_labels[k].config(text=str(v))
        self.dash_tree.delete(*self.dash_tree.get_children())
        for r in rows:self.dash_tree.insert("","end",values=(r["data"],r["tipo"],r["horario"],r["endereco"],r["status"]))

    def refresh_combos(self):
        with db() as c:
            clients=c.execute("SELECT id,nome FROM clientes ORDER BY nome").fetchall()
            items=c.execute("SELECT id,nome,valor FROM itens ORDER BY nome").fetchall()
        self.client_map={f'{r["id"]} - {r["nome"]}':r["id"] for r in clients}
        self.client_combo["values"]=list(self.client_map)
        self.item_map={f'{r["id"]} - {r["nome"]}':(r["id"],r["valor"]) for r in items}
        self.item_combo["values"]=list(self.item_map)

    def save_item(self):
        v=self.item_vars
        if not v["nome"].get().strip():return messagebox.showwarning("Atenção","Informe o nome do material.")
        try:q=int(v["quantidade"].get() or 1);val=parse_money(v["valor"].get())
        except:return messagebox.showerror("Dados inválidos","Quantidade e valor devem ser numéricos.")
        if q<0 or val<0:return messagebox.showerror("Dados inválidos","Não use valores negativos.")
        with db() as c:
            if self.item_edit_id:
                c.execute("UPDATE itens SET codigo=?,nome=?,categoria=?,quantidade=?,valor=?,observacoes=?,foto=? WHERE id=?",
                    (v["codigo"].get(),v["nome"].get(),v["categoria"].get(),q,val,v["obs"].get(),v["foto"].get(),self.item_edit_id))
            else:
                c.execute("INSERT INTO itens(codigo,nome,categoria,quantidade,valor,observacoes,foto) VALUES(?,?,?,?,?,?,?)",
                    (v["codigo"].get(),v["nome"].get(),v["categoria"].get(),q,val,v["obs"].get(),v["foto"].get()))
        self.item_edit_id=None
        self.clear_vars(v);self.refresh_all();messagebox.showinfo("Salvo","Material salvo.")

    def choose_item_photo(self):
        path=filedialog.askopenfilename(title="Escolher foto",filetypes=[("Imagens","*.png *.jpg *.jpeg *.gif *.bmp"),("Todos","*.*")])
        if path:self.item_vars["foto"].set(path)

    def edit_item(self):
        sel=self.item_tree.selection()
        if not sel:return messagebox.showwarning("Atenção","Selecione um material.")
        iid=self.item_tree.item(sel[0])["values"][0]
        with db() as c:r=c.execute("SELECT * FROM itens WHERE id=?",(iid,)).fetchone()
        if r:
            self.item_edit_id=iid
            for k,col in [("codigo","codigo"),("nome","nome"),("categoria","categoria"),("quantidade","quantidade"),("valor","valor"),("obs","observacoes"),("foto","foto")]:
                self.item_vars[k].set(str(r[col] or ""))
            messagebox.showinfo("Edição","Altere os campos e clique em Salvar item.")

    def delete_item(self):
        sel=self.item_tree.selection()
        if not sel:return messagebox.showwarning("Atenção","Selecione um item.")
        iid=self.item_tree.item(sel[0])["values"][0]
        if messagebox.askyesno("Confirmar","Excluir este item do acervo?"):
            with db() as c:c.execute("DELETE FROM itens WHERE id=?",(iid,))
            self.refresh_all()

    def save_client(self):
        v=self.client_vars
        if not v["nome"].get().strip():return messagebox.showwarning("Atenção","Informe o nome do cliente.")
        with db() as c:
            vals=(v["nome"].get(),v["documento"].get(),v["telefone"].get(),v["email"].get(),v["endereco"].get(),v["obs"].get())
            if self.client_edit_id:
                c.execute("UPDATE clientes SET nome=?,documento=?,telefone=?,email=?,endereco=?,observacoes=? WHERE id=?",vals+(self.client_edit_id,))
            else:
                c.execute("INSERT INTO clientes(nome,documento,telefone,email,endereco,observacoes) VALUES(?,?,?,?,?,?)",vals)
        self.client_edit_id=None
        self.clear_vars(v);self.refresh_all();messagebox.showinfo("Salvo","Cliente salvo.")

    def edit_client(self):
        sel=self.client_tree.selection()
        if not sel:return messagebox.showwarning("Atenção","Selecione um cliente.")
        iid=self.client_tree.item(sel[0])["values"][0]
        with db() as c:r=c.execute("SELECT * FROM clientes WHERE id=?",(iid,)).fetchone()
        if r:
            self.client_edit_id=iid
            for k,col in [("nome","nome"),("documento","documento"),("telefone","telefone"),("email","email"),("endereco","endereco"),("obs","observacoes")]:
                self.client_vars[k].set(r[col] or "")
            messagebox.showinfo("Edição","Altere os campos e clique em Salvar cliente.")

    def delete_client(self):
        sel=self.client_tree.selection()
        if not sel:return messagebox.showwarning("Atenção","Selecione um cliente.")
        iid=self.client_tree.item(sel[0])["values"][0]
        if messagebox.askyesno("Confirmar","Excluir este cliente? Clientes com contratos não podem ser excluídos."):
            try:
                with db() as c:c.execute("DELETE FROM clientes WHERE id=?",(iid,))
                self.refresh_all()
            except sqlite3.IntegrityError:messagebox.showerror("Não foi possível","Este cliente possui contratos vinculados.")

    def add_contract_item(self):
        key=self.co_item.get()
        if key not in self.item_map:return messagebox.showwarning("Atenção","Cadastre e selecione um material.")
        try:q=int(self.co_qty.get());val=parse_money(self.co_unit.get() or str(self.item_map[key][1]))
        except:return messagebox.showerror("Dados inválidos","Quantidade e valor unitário devem ser numéricos.")
        if q<1 or val<0:return messagebox.showerror("Dados inválidos","Informe quantidade maior que zero e valor válido.")
        iid=self.item_map[key][0]
        name=key.split(" - ",1)[1]
        self.contract_lines.append({"item_id":iid,"nome":name,"qtd":q,"unit":val})
        self.co_tree.insert("","end",values=(name,q,money(val),money(q*val)))
        self.co_total.set(f"{sum(x['qtd']*x['unit'] for x in self.contract_lines):.2f}".replace(".",","))

    def clear_contract(self):
        self.co_client.set("");self.co_event.set(date.today().isoformat());self.co_ret.set("");self.co_dev.set("")
        self.co_addr.set("");self.co_total.set("0,00");self.co_sinal.set("0,00");self.co_obs.set("")
        self.co_item.set("");self.co_qty.set("1");self.co_unit.set("0,00")
        self.contract_lines=[];self.co_tree.delete(*self.co_tree.get_children())

    def save_contract(self):
        client=self.client_map.get(self.co_client.get())
        if not client:return messagebox.showwarning("Atenção","Selecione um cliente.")
        if not self.co_event.get().strip():return messagebox.showwarning("Atenção","Informe a data do evento.")
        try:
            datetime.strptime(self.co_event.get(),"%Y-%m-%d")
            total=parse_money(self.co_total.get());sinal=parse_money(self.co_sinal.get())
            if total<0 or sinal<0:raise ValueError()
        except:return messagebox.showerror("Dados inválidos","Confira as datas (AAAA-MM-DD) e valores.")
        if not self.contract_lines:return messagebox.showwarning("Atenção","Adicione pelo menos um material ao contrato.")
        start=self.co_ret.get().strip() or self.co_event.get().strip()
        end=self.co_dev.get().strip() or self.co_event.get().strip()
        try:
            datetime.strptime(start,"%Y-%m-%d"); datetime.strptime(end,"%Y-%m-%d")
            if end < start: raise ValueError()
        except:return messagebox.showerror("Datas inválidas","Confira retirada e devolução. A devolução não pode ser anterior à retirada.")
        with db() as c:
            for item_id in set(x["item_id"] for x in self.contract_lines):
                requested=sum(x["qtd"] for x in self.contract_lines if x["item_id"]==item_id)
                stock=c.execute("SELECT quantidade,nome FROM itens WHERE id=?",(item_id,)).fetchone()
                reserved=c.execute("""SELECT COALESCE(SUM(ci.quantidade),0) total
                    FROM contrato_itens ci JOIN contratos co ON co.id=ci.contrato_id
                    WHERE ci.item_id=? AND co.status='Ativo'
                    AND COALESCE(NULLIF(co.retirada,''),co.data_evento)<=?
                    AND COALESCE(NULLIF(co.devolucao,''),co.data_evento)>=?""",(item_id,end,start)).fetchone()["total"]
                if reserved+requested>stock["quantidade"]:
                    return messagebox.showerror("Estoque indisponível",
                        f"{stock['nome']}: existem {stock['quantidade']} unidade(s), {reserved} já reservada(s) nesse período e você está tentando reservar {requested}.")
            cur=c.execute("""INSERT INTO contratos(cliente_id,data_evento,retirada,devolucao,endereco_evento,valor_total,sinal,observacoes,criado_em)
                VALUES(?,?,?,?,?,?,?,?,?)""",(client,self.co_event.get(),self.co_ret.get(),self.co_dev.get(),self.co_addr.get(),total,sinal,self.co_obs.get(),datetime.now().isoformat(timespec="seconds")))
            cid=cur.lastrowid
            for x in self.contract_lines:
                c.execute("INSERT INTO contrato_itens(contrato_id,item_id,descricao,quantidade,valor_unit) VALUES(?,?,?,?,?)",
                          (cid,x["item_id"],x["nome"],x["qtd"],x["unit"]))
        pdf=self.generate_pdf(cid)
        self.refresh_all();self.clear_contract()
        messagebox.showinfo("Contrato salvo",f"Contrato nº {cid} salvo.\nPDF gerado em:\n{pdf}")

    def generate_pdf(self,cid):
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib import colors
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.enums import TA_CENTER
        except ImportError:
            messagebox.showerror("Biblioteca ausente","Instale o ReportLab com: pip install reportlab")
            return ""
        with db() as c:
            co=c.execute("SELECT co.*,cl.* FROM contratos co JOIN clientes cl ON cl.id=co.cliente_id WHERE co.id=?",(cid,)).fetchone()
            lines=c.execute("SELECT * FROM contrato_itens WHERE contrato_id=?",(cid,)).fetchall()
        path=PDF_DIR/f"Contrato_{cid:04d}.pdf"
        doc=SimpleDocTemplate(str(path),pagesize=A4,rightMargin=42,leftMargin=42,topMargin=42,bottomMargin=42)
        styles=getSampleStyleSheet()
        with db() as c:
            cfg={r["chave"]:r["valor"] for r in c.execute("SELECT chave,valor FROM configuracoes").fetchall()}
        company=cfg.get("empresa","")
        logo=cfg.get("logo","")
        clauses=cfg.get("clausulas","")
        story=[]
        if logo and Path(logo).exists():
            try:
                from reportlab.platypus import Image
                story.append(Image(logo,width=100,height=55,kind="proportional"))
            except: pass
        if company:story.append(Paragraph(company.replace("&","&amp;"),ParagraphStyle("Company",parent=styles["Heading2"],alignment=TA_CENTER)))
        story += [Paragraph("CONTRATO DE LOCAÇÃO DE MATERIAIS",ParagraphStyle("T",parent=styles["Title"],fontSize=15,alignment=TA_CENTER,textColor=colors.HexColor("#263b58"))),Spacer(1,18)]
        def p(s):return Paragraph(str(s or "").replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("\n","<br/>"),styles["BodyText"])
        story += [Paragraph(f"<b>CONTRATO Nº {cid:04d}</b>",styles["Heading2"]),Spacer(1,8)]
        story += [p(f"<b>LOCATÁRIO(A):</b> {co['nome']}"),p(f"<b>CPF/CNPJ:</b> {co['documento']}  <b>Telefone:</b> {co['telefone']}"),
                  p(f"<b>Endereço:</b> {co['endereco']}"),Spacer(1,10)]
        story += [p(f"<b>Data do evento:</b> {co['data_evento']}  <b>Retirada:</b> {co['retirada']}  <b>Devolução:</b> {co['devolucao']}"),
                  p(f"<b>Local do evento:</b> {co['endereco_evento']}"),Spacer(1,12)]
        data=[["Material","Qtd.","Valor unit.","Subtotal"]]
        for x in lines:data.append([x["descricao"],str(x["quantidade"]),money(x["valor_unit"]),money(x["quantidade"]*x["valor_unit"])])
        t=Table(data,colWidths=[245,45,95,105],repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#263b58")),("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("GRID",(0,0),(-1,-1),.4,colors.HexColor("#cbd2da")),("PADDING",(0,0),(-1,-1),7),
            ("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
        story += [t,Spacer(1,14),p(f"<b>Valor total:</b> {money(co['valor_total'])}"),
                  p(f"<b>Sinal/entrada:</b> {money(co['sinal'])}"),
                  p(f"<b>Saldo:</b> {money(co['valor_total']-co['sinal'])}"),Spacer(1,10),
                  p(f"<b>Observações:</b> {co['observacoes']}"),Spacer(1,10)]
        if clauses:
            story += [Paragraph("CONDIÇÕES E CLÁUSULAS",styles["Heading2"]),p(clauses),Spacer(1,12)]
        story += [Spacer(1,25),
                  p("As partes declaram estar de acordo com as condições desta locação e assinam abaixo."),
                  Spacer(1,45)]
        sig=Table([["____________________________________","____________________________________"],["LOCADOR(A)","LOCATÁRIO(A)"]],colWidths=[245,245])
        sig.setStyle(TableStyle([("ALIGN",(0,0),(-1,-1),"CENTER"),("TOPPADDING",(0,0),(-1,-1),6)]))
        story.append(sig)
        doc.build(story)
        return str(path)

    def open_contract_pdf(self):
        sel=self.contract_tree.selection()
        if not sel:return messagebox.showwarning("Atenção","Selecione um contrato.")
        cid=int(self.contract_tree.item(sel[0])["values"][0]);path=PDF_DIR/f"Contrato_{cid:04d}.pdf"
        if not path.exists():path=Path(self.generate_pdf(cid))
        if path and path.exists():
            if sys.platform=="win32":os.startfile(path)
            else:messagebox.showinfo("PDF",str(path))

    def generate_receipt(self):
        sel=self.contract_tree.selection()
        if not sel:return messagebox.showwarning("Atenção","Selecione um contrato.")
        cid=int(self.contract_tree.item(sel[0])["values"][0])
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
            from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
            from reportlab.lib.enums import TA_CENTER
        except ImportError:return messagebox.showerror("Biblioteca ausente","Instale reportlab: py -m pip install reportlab")
        with db() as c:
            co=c.execute("SELECT co.*,cl.nome,cl.documento FROM contratos co JOIN clientes cl ON cl.id=co.cliente_id WHERE co.id=?",(cid,)).fetchone()
            cfg={r["chave"]:r["valor"] for r in c.execute("SELECT chave,valor FROM configuracoes").fetchall()}
        path=PDF_DIR/f"Recibo_{cid:04d}.pdf";styles=getSampleStyleSheet()
        doc=SimpleDocTemplate(str(path),pagesize=A4)
        story=[]
        if cfg.get("empresa"):story.append(Paragraph(cfg["empresa"],styles["Heading2"]))
        story += [Paragraph("RECIBO DE PAGAMENTO",ParagraphStyle("R",parent=styles["Title"],alignment=TA_CENTER)),Spacer(1,30),
            Paragraph(f"Recebemos de <b>{co['nome']}</b> (CPF/CNPJ: {co['documento'] or 'não informado'}) a quantia de <b>{money(co['sinal'])}</b>, referente ao sinal/entrada do contrato de locação nº {cid:04d}.",styles["BodyText"]),
            Spacer(1,15),Paragraph(f"Valor total do contrato: {money(co['valor_total'])}",styles["BodyText"]),
            Paragraph(f"Saldo restante: {money(co['valor_total']-co['sinal'])}",styles["BodyText"]),
            Spacer(1,35),Paragraph(f"Data de emissão: {date.today().strftime('%d/%m/%Y')}",styles["BodyText"]),Spacer(1,55),
            Paragraph("________________________________________<br/>Assinatura / responsável",ParagraphStyle("S",parent=styles["BodyText"],alignment=TA_CENTER))]
        doc.build(story)
        if sys.platform=="win32":os.startfile(path)
        messagebox.showinfo("Recibo gerado",f"Arquivo salvo em:\n{path}")

    def finish_contract(self):
        sel=self.contract_tree.selection()
        if not sel:return messagebox.showwarning("Atenção","Selecione um contrato.")
        cid=int(self.contract_tree.item(sel[0])["values"][0])
        with db() as c:c.execute("UPDATE contratos SET status='Concluído' WHERE id=?",(cid,))
        self.refresh_all()

    def save_agenda(self):
        v=self.ag_vars
        if not v["data"].get().strip():return messagebox.showwarning("Atenção","Informe a data.")
        try:datetime.strptime(v["data"].get(),"%Y-%m-%d")
        except:return messagebox.showerror("Data inválida","Use o formato AAAA-MM-DD.")
        with db() as c:c.execute("INSERT INTO agenda(tipo,data,horario,endereco,observacoes) VALUES(?,?,?,?,?)",
            (v["tipo"].get(),v["data"].get(),v["horario"].get(),v["endereco"].get(),v["obs"].get()))
        for x in v.values():x.set("")
        v["tipo"].set("Entrega");v["data"].set(date.today().isoformat())
        self.refresh_all()

    def finish_agenda(self):
        sel=self.ag_tree.selection()
        if not sel:return messagebox.showwarning("Atenção","Selecione um compromisso.")
        iid=self.ag_tree.item(sel[0])["values"][0]
        with db() as c:c.execute("UPDATE agenda SET status='Concluído' WHERE id=?",(iid,))
        self.refresh_all()

    def delete_agenda(self):
        sel=self.ag_tree.selection()
        if not sel:return messagebox.showwarning("Atenção","Selecione um compromisso.")
        iid=self.ag_tree.item(sel[0])["values"][0]
        if messagebox.askyesno("Confirmar","Excluir este compromisso?"):
            with db() as c:c.execute("DELETE FROM agenda WHERE id=?",(iid,))
            self.refresh_all()

if __name__=="__main__":
    App().mainloop()
