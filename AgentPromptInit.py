"""
Le précédent code a pour fonction la définition d'une interface / agent afin de créer le prompt initial utile pour le code principal.
"""
import tkinter as tk
from tkinter import filedialog
from openai import OpenAI

class RecupInterfaceClass:
    def __init__(self, on_submit=None, title="Interface CV, Poste"):
        self.on_submit = on_submit
        self.root = tk.Tk(); self.root.title(title); 
        self.root.geometry("600x400")
        self.pdf_path = ""; self.rubrique1 = ""; self.rubrique2 = ""

        tk.Button(self.root, text="📂 Ouvrir votre CV", command=self.ouvrir_pdf).pack(pady=10)
        self.label_pdf = tk.Label(self.root, text="Aucun fichier sélectionné"); self.label_pdf.pack()
        tk.Label(self.root, text="Informations supplémentaires sur votre profil :").pack(); self.entree1 = tk.Text(self.root, height=4, width=70); self.entree1.pack(pady=5)
        tk.Label(self.root, text="Offre d'emploi / informations sur le poste :").pack(); self.entree2 = tk.Text(self.root, height=4, width=70); self.entree2.pack(pady=5)
        tk.Button(self.root, text="Valider", command=self.valider, bg="#BABCF8", fg="#1e1e1e").pack(pady=15)
        

    def ouvrir_pdf(self):
        f = filedialog.askopenfilename(title="Choisir un fichier PDF", filetypes=[("Fichiers PDF", "*.pdf")])
        if f: self.pdf_path = f; self.label_pdf.config(text=f"PDF sélectionné : {f}")

    def valider(self):
        self.rubrique1 = self.entree1.get("1.0", tk.END).strip()
        self.rubrique2 = self.entree2.get("1.0", tk.END).strip()
        # Callback avec les valeurs
        self.root.destroy()

    def get_values(self):
        return {"cv": self.pdf_path, "InformationsSups": self.rubrique1, "OffreEmploi": self.rubrique2}

    def run(self): self.root.mainloop()

def create_prompt_agent(dict_infos,api_key):
    prompt_init  = """ 
        Analyse et synthétise les informations contenues dans :
            le CV joint (PDF)
            les informations complémentaires fournies
            l’offre d’emploi ci-dessous

        Produis un résumé complet, fidèle et structuré, sans omettre aucun élément important.
        Le résultat doit être présenté sous une forme claire et hiérarchique (titres, sous-titres, puces) pour être directement exploitable par un second agent chargé de la préparation d’entretien.
        Rattache les projets réalisés aux différentes experiences professionnelles, et sépare les projets personnels.
        Résume le profil candidat, et la description du poste. Sépare ces deux éléments.
        N'inclus pas les informations complémentaires / offre d'emploi si elles n'ont pas été fournies.
        Réponse uniquement, sans remarques, ni notes, ni aucune questions / recommandation ajoutée. JUSTE LA SYNTHESE.

            [INFOS_SUPPLÉMENTAIRES]
            {{EXTRA_INFO}}

            [OFFRE_D_EMPLOI]
            {{JOB_POSTING}}
    """
    
    prompt_init = prompt_init.replace("{{EXTRA_INFO}}", dict_infos["InformationsSups"])
    prompt_init = prompt_init.replace("{{JOB_POSTING}}", dict_infos["OffreEmploi"])

    client = OpenAI(api_key=api_key)

    if "cv" in list(dict_infos.keys()):

        file = client.files.create(
            file=open(dict_infos["cv"], "rb"),
            purpose="user_data"
        )

        input_model=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_file",
                        "file_id": file.id,
                    },
                    {
                        "type": "input_text",
                        "text": prompt_init,
                    },
                ]
            }
        ]
    else:
        input_model=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": prompt_init,
                    },
                ]
            }
        ]

    print("Generation du prompt...")
    response = client.responses.create(
        model="gpt-5-mini",
        input= input_model,
        )

    return response.output_text
