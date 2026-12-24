def main():
    from dotenv import load_dotenv
    from .ui import App
    import tkinter as tk
    load_dotenv(); root=tk.Tk(); App(root); root.mainloop()
if __name__=='__main__': main()
