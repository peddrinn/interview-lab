def main():
    from .ui import App
    from .config import ROOT
    import os
    import tkinter as tk
    os.chdir(ROOT)
    root = tk.Tk()
    App(root)
    root.mainloop()

if __name__ == '__main__':
    main()
