from pathlib import Path
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .core import Rules, analyze, collect, write_csv

def launch():
    root = tk.Tk()
    root.title("ShortsCheck | Video preflight")
    root.geometry("1050x700")
    root.minsize(800, 550)
    root.configure(bg="#0d1728")
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", rowheight=29, font=("Arial", 10))
    header = tk.Frame(root, bg="#0d1728", padx=22, pady=17)
    header.pack(fill="x")
    tk.Label(header, text="SHORTSCHECK", font=("Arial", 23, "bold"), fg="#61e4c5", bg="#0d1728").pack(anchor="w")
    tk.Label(header, text="Local video preflight • your media never leaves your computer",
             font=("Arial", 11), fg="#c9d6e4", bg="#0d1728").pack(anchor="w")
    bar = ttk.Frame(root, padding=12)
    bar.pack(fill="x")
    min_s = tk.StringVar(value="60")
    max_s = tk.StringVar(value="180")
    require = tk.BooleanVar(value=False)
    status = tk.StringVar(value="Select videos or a folder to check.")
    reports = []
    buttons = []
    def choose_files():
        names = filedialog.askopenfilenames(filetypes=[("Video files", "*.mp4 *.mov *.mkv *.webm *.m4v *.avi"), ("All files", "*")])
        if names:
            start(names)
    def choose_folder():
        name = filedialog.askdirectory()
        if name:
            start([name])
    def start(paths):
        try:
            rules = Rules(min_seconds=float(min_s.get()), max_seconds=float(max_s.get()), require_srt=require.get())
        except ValueError as e:
            messagebox.showerror("Invalid duration target", str(e))
            return
        files = collect(paths)
        if not files:
            messagebox.showinfo("No videos", "No supported video files were found.")
            return
        for b in buttons:
            b.config(state="disabled")
        table.delete(*table.get_children())
        reports.clear()
        status.set(f"Checking {len(files)} video(s)…")
        details.config(state="normal")
        details.delete("1.0", "end")
        details.config(state="disabled")
        def worker():
            result = []
            for i, path in enumerate(files, 1):
                result.append(analyze(path, rules))
                root.after(0, lambda i=i: status.set(f"Checked {i} / {len(files)}"))
            root.after(0, lambda: finish(result))
        threading.Thread(target=worker, daemon=True).start()
    def finish(result):
        reports[:] = result
        for i, report in enumerate(result):
            m = report.metadata
            table.insert("", "end", iid=str(i), values=(Path(report.file).name, report.status,
                        f"{m.get('duration', 0):.2f}", f"{m.get('width', '?')} × {m.get('height', '?')}",
                        m.get("fps", "?")), tags=(report.status,))
        for b in buttons:
            b.config(state="normal")
        status.set(f"{len(reports)} checked   |   {sum(r.status=='PASS' for r in reports)} PASS   |   {sum(r.status=='WARN' for r in reports)} WARN   |   {sum(r.status=='FAIL' for r in reports)} FAIL")
        if reports:
            table.selection_set("0")
            show_detail()
    def show_detail(event=None):
        choice = table.selection()
        if not choice:
            return
        r = reports[int(choice[0])]
        details.config(state="normal")
        details.delete("1.0", "end")
        details.insert("end", r.file + "\n\n")
        for f in r.findings:
            details.insert("end", f"{f.level:<5} {f.check}: {f.detail}\n", f.level)
        details.config(state="disabled")
    def export():
        if not reports:
            return
        name = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")], initialfile="shortscheck-report.csv")
        if name:
            try:
                write_csv(reports, name)
            except OSError as e:
                messagebox.showerror("Export failed", str(e))
            else:
                status.set(f"Report saved: {name}")
    for label, cmd in [("Select videos", choose_files), ("Scan folder", choose_folder), ("Export CSV", export)]:
        b = ttk.Button(bar, text=label, command=cmd)
        b.pack(side="left", padx=3)
        buttons.append(b)
    ttk.Label(bar, text="Duration >").pack(side="left", padx=(12, 2))
    ttk.Entry(bar, textvariable=min_s, width=5).pack(side="left")
    ttk.Label(bar, text="≤").pack(side="left", padx=4)
    ttk.Entry(bar, textvariable=max_s, width=5).pack(side="left")
    ttk.Label(bar, text="sec").pack(side="left", padx=3)
    ttk.Checkbutton(bar, text="Require SRT", variable=require).pack(side="right")
    body = ttk.Frame(root, padding=(12, 0, 12, 10))
    body.pack(fill="both", expand=True)
    table = ttk.Treeview(body, columns=("name", "status", "duration", "resolution", "fps"), show="headings", height=9, selectmode="browse")
    for col, title, width in (("name", "File", 360), ("status", "Status", 90), ("duration", "Seconds", 90),
                              ("resolution", "Resolution", 130), ("fps", "FPS", 80)):
        table.heading(col, text=title)
        table.column(col, width=width, anchor="w" if col=="name" else "center", stretch=col=="name")
    table.tag_configure("PASS", foreground="#087e65")
    table.tag_configure("WARN", foreground="#a56700")
    table.tag_configure("FAIL", foreground="#b52c36")
    scroll = ttk.Scrollbar(body, orient="vertical", command=table.yview)
    table.config(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    table.pack(fill="both", expand=True)
    table.bind("<<TreeviewSelect>>", show_detail)
    details = tk.Text(root, height=12, padx=15, pady=10, bg="#f4f7fb", fg="#1a2637", wrap="word", font=("Arial", 11))
    details.pack(fill="both", expand=True, padx=12, pady=(0, 8))
    for level, color in [("PASS", "#087e65"), ("WARN", "#9e6200"), ("FAIL", "#b52c36")]:
        details.tag_config(level, foreground=color)
    details.config(state="disabled")
    ttk.Label(root, textvariable=status, padding=10).pack(fill="x")
    root.mainloop()
