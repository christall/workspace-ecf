#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Génère le classeur des correspondances LogePlan → GPLearn gp3301
(à soumettre à Guillaume pour validation — décisions 7.3 et 7.10 du plan).

Usage : python3 gen_correspondances.py
Sortie : /workspace/Logeplan_CSV/import/correspondances_logeplan_gplearn.xlsx

Dépendances : openpyxl dans ./vendor (pip install --target vendor openpyxl pymysql).
Les référentiels gp3301 ci-dessous sont un instantané du 30/11/2026 (recette, après
rafraîchissement depuis la prod) — à mettre à jour ici si gp3301 évolue.
"""
import csv, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'vendor'))
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

LP = '/workspace/Logeplan_CSV/Les Tables migration'
OUT = os.path.join(os.path.dirname(__file__), 'correspondances_logeplan_gplearn.xlsx')

# ---------------------------------------------------------------- référentiels gp3301 (instantané)
GP_PERMIS = {1:'Permis AM',2:'Permis A1',3:'Permis A2',4:'Permis B1',5:'Permis B',6:'Permis Bea',
             7:'Permis Bea aménagé',8:'Permis BE',9:'Permis Bateau Fluvial',10:'Permis Bateau Côtier',
             11:'Permis Bateau hauturier',12:'Formation ETG',13:'Régularisation A1 7h',14:'Régularisation A 7h',
             15:'Formation B78 7h',16:'Formation B96 7h',17:'Formation Post Permis',18:'Développer les mobilités',
             19:'MSRE',20:'PAP',30:'TAXI',41:'Titre pro ECSR-Taxi',42:'EC',43:'D',44:'Titre pro logistique',99:'Aucun'}
GP_FILIERES = {1:'AAC',2:'CS',3:'AAC EDUC',18:'ANNU',20:'Cyclo',21:'Voiturette',22:'Traditionnelle',
               24:'Formation ETG B',26:'Préparation au Permis B',27:'Formation ETGM',28:'Continue',
               29:'Mobilité',30:'Initiale'}
GP_FAMILLES = {'00':'Hors activité','25':'Enfance Jeunesse','26':'Permis AM','35':'MSRE','40':'BEPECASER / Titre pro',
               '44':'Taxi','45':'Handi','52':'Permis B','53':'Permis Bea','54':'Permis Bea aménagé',
               '55':'B78 vers B 7h','56':'Formation B96','57':'Permis BE','59':'Permis B1','61':'Permis A1',
               '63':'MSRE moto','65':'Permis A2','66':'Permis A2 Boite auto','67':'Formation 7h A1',
               '69':'Formation 7h A','71':'Permis C','73':'Permis D','80':'Permis Bateau','99':'(à répartir)'}
GP_TVA = {'000':'régul 0%','100':'TVA 10%','186':'TVA 18.6%','196':'TVA 19.6%','200':'TVA 20%',
          '206':'TVA 20,6%','505':'TVA 5,5%','EXO':'Sans TVA','RETG':'Redevance ETG'}
GP_NATURES = {1:'Elève',2:'Prospect',3:'Elève clôturé',11:'Conduite supervisée',15:'Prospect Clôturé',16:'Abandon de formation'}
# codes produits gp3301 existants (30/11/2026)
GP_CODES = {'','AB','ABEC','ADMI','ADMP','AE','AHC','CASQ','CD','CNEV','CVM','Camp','DIV','EI','EI B','EP',
            'GTS','KSC','LCC','LCI','LCP1','LCP2','LCP3','LCP4','LOC','LST','PAP','PC','PEP','PHC','PIST',
            'PPH1','PPH2','PPH3','PPH4','PRAT','RCOM','REM','RETG','RVCF','RVP','RVPT','RVPr','RVT2','SE',
            'TGD','TH','TWEB','WEB','WEBX','_ABJ','_ABS','_CEP','_CET','_COM','_CP','_DEP','_ENC','_FER',
            '_FOR','_LE','_MAL','_REC','_REU','_RPA','_TEA','_VM','_VNT','_WPA','plat'}
GP_PROD_NOMS = {'EI':'Evaluation Initiale','EI B':'bilan de conduite','AE':'Accompagnement examen th',
                'PC':'Accompagnement Circulation','PHC':'Accompagnement Hors Circulation','AHC':'Accompagnement hors circulation',
                'PIST':'MOTO OU VERIFICATIONS TECHNIQUE DU VEHICULE','TH':'Formation Théorique','LCI':'Leçons de Conduite Individuelle',
                'LCC':'Leçons de conduite Collective','LST':'leçon de conduite stage','WEB':'Webformation',
                'TWEB':'Ma classe virtuelle','WEBX':'Code de la route en live','TGD':'simulateur de conduite',
                'RVP':'Rendez Vous Pédagogique Pratique','RVPT':'Rendez Vous Pédagogique Théorique',
                'RVPr':'Rendez vous Préalable','RVT2':'rendez vous pédagogique théorique 2','RVCF':'Rendez-vous avec un Conseiller',
                'ADMI':"Frais d'inscription",'ADMP':'Gestion Administrative Pratique','EP':'Edition de permis',
                'RETG':'Redevance ETG','REM':'Remise','RCOM':'Remise Commerciale','DIV':'Divers',
                'PEP':'Pertes et profils','CD':'Clients douteux (perte de CA)','CASQ':'Casque','GTS':'Gants',
                'LOC':'location','PAP':'Permis à Points','SE':'Sécurité en entreprise','plat':'plateau moto',
                '_MAL':'maladie','_CP':'Congés Payés','_REC':'récup','_ABS':'absence/repos','_REU':'réunion',
                '_TEA':'trajets entre agences','_WPA':'Activité partielle','_VM':'Visite médicale','_FOR':'formation',
                'KSC':'kit sanitaire Covid 19','PRAT':'Formation Pratique B','PPH1':'Piste phase 1','PPH2':'Piste phase 2',
                'PPH3':'Piste phase 3','PPH4':'Piste phase 4','LCP1':'Leçon de conduite collective phase 1',
                'LCP2':'Leçon de conduite collective phase 2','LCP3':'Leçon de conduite collective phase 3',
                'LCP4':'Leçon de conduite collective phase 4','AB':'Accueil bureau','ABEC':'Accueil bureau - Encadrement code',
                'CNEV':'Convention Nevea','CVM':'Classe Virtuelle Moto','Camp':'Séjour à vocation éducative',
                '_ABJ':'absence Justifiée','_CEP':'Congé Evt Perso','_CET':'Congé épargne temps','_COM':'Communication',
                '_DEP':'déplacement','_ENC':'encadrement','_FER':'jour férié','_LE':"_lieu d'embauche",
                '_RPA':'Repas','_VNT':'Vente véhicule'}

# ---------------------------------------------------------------- correspondances produits
# décision : 'R' = réutiliser un code gp3301 existant, 'C' = créer (code proposé en 4 caractères)
PROD_MAP = {
 # code LP : (décision, code gp3301 proposé, commentaire)
 'EVAL':  ('R','EI','évaluation initiale'),
 'BEAEV': ('C','EVAB','éval initiale BEA — pas d\'équivalent gp3301 (variante BEA)'),
 'TETGD': ('R','EI','évaluation sur simulateur TGD → type évaluation (à valider)'),
 'TCS':   ('R','TH',''),
 'XTCS':  ('R','TH','variante EXO → fusionnée (l\'exo se gère via horsfact)'),
 'FCODE': ('R','TH','forfait code'),
 'FCSUP': ('R','TH','cours supplémentaire code'),
 'FANNU': ('R','TH','forfait code annulation permis'),
 'TH125': ('R','TH','théorie moto'),
 'TBSR':  ('R','TH','théorie AM'),
 'PT':    ('R','AE','accompagnement examen théorique'),
 'XPT':   ('R','AE','variante EXO'),
 'PCB':   ('R','PC','accompagnement circulation B'),
 'PCBA':  ('R','PC','variante BEA'),
 'XPCB':  ('R','PC','variante EXO'),
 'PCM':   ('R','PC','présentation circulation moto'),
 'PPM':   ('R','PIST','présentation plateau moto'),
 'PLM':   ('R','PIST','plateau moto'),
 'PL125': ('R','PIST','plateau A1/A'),
 'PLST':  ('R','PIST','plateau supplémentaire'),
 'PLMA1': ('R','PIST','circulation/plateau 3h 125'),
 'PISTS': ('R','PIST','piste stage 2 élèves'),
 'PSTL':  ('R','PIST','piste stage lundi'),
 'PFRAC': ('R','PIST','piste fractionné 2 élèves'),
 'XPFRA': ('R','PIST','variante EXO'),
 'PANNU': ('R','PIST','piste annulation'),
 'PBSR':  ('R','PIST','plateau AM'),
 'PISTE': ('R','LOC','location piste (facturation interne IFP)'),
 'LC':    ('R','LCI','leçon de conduite individuelle'),
 'XLC':   ('R','LCI','variante EXO'),
 'LCBA':  ('R','LCI','variante boîte auto (à valider : créer un code BEA ?)'),
 'XAUTO': ('R','LCI','variante EXO auto'),
 'CSTG':  ('R','LST','leçon de conduite stage'),
 'CIRCS': ('R','LCC','circulation stage 2 élèves'),
 'CM2':   ('R','LCC','circulation moto 2h/3'),
 'CM2C':  ('R','LCC','circulation moto 2h régul'),
 'CM125': ('R','LCC','circulation A1/A'),
 'CMST':  ('R','LCC','circulation moto supplémentaire'),
 'XCM2':  ('R','LCC','variante EXO'),
 'MOD1':  ('C','MOD1','module 1 découverte pratique — pas d\'équivalent gp3301'),
 'MOD2':  ('C','MOD2','module 2 simul stage'),
 'MOD3':  ('C','MOD3','module 3 assurance'),
 'MOD4':  ('C','MOD4','module 4 voyage école stage'),
 'MOD5':  ('C','MOD5','module 5 secourisme'),
 'MOD6':  ('C','MOD6','module prepa permis'),
 'TMOD1': ('C','TMOD','module 1 découverte théorique'),
 'MOD2F': ('C','MD2F','module 2 simul fractionné'),
 'MOD4F': ('C','MD4F','module 4 voyage école fractionné'),
 'MODST': ('C','MDST','module découverte stage 2026'),
 'MDBEA': ('C','MDBE','module découverte BEA'),
 'RVP1':  ('R','RVP',''),
 'RVP2':  ('R','RVP',''),
 'PRVPB': ('R','RVP',''),
 'RV1BA': ('R','RVP','variante BEA'),
 'RV2BA': ('R','RVP','variante BEA'),
 'RVT1':  ('R','RVPT',''),
 'RVT2':  ('R','RVT2',''),
 'TRVPB': ('R','RVPT',''),
 'PRVAA': ('R','RVPr','rdv préalable AAC'),
 'PRVB':  ('R','RVPr','rdv préalable B'),
 'PRB':   ('R','RVPr','rdv préalable B BEA'),
 'PRAAC': ('R','RVPr','rdv préalable AAC BEA'),
 'TRVAA': ('R','RVPr','variante EXO'),
 'TRVB':  ('R','RVPr','variante EXO'),
 'INSC':  ('R','ADMI',''),
 'XINSC': ('R','ADMI','variante EXO'),
 'FADMI': ('R','ADMI','frais administratifs IFP'),
 'ADMP':  ('R','ADMP',''),
 'FPEAD': ('R','ADMI','frais administratifs IFP.E'),
 'POCH':  ('C','POCH','pochette pédagogique — pas d\'équivalent gp3301'),
 'XPOCH': ('C','POCH','variante EXO'),
 'POBSR': ('C','POCH','pochette pédagogique AM'),
 'WEBFO': ('R','WEB',''),
 'WEBMO': ('R','WEB','webformation moto'),
 'SIMU':  ('R','TGD','simulateur'),
 'SIMUF': ('R','TGD','simulateur forfaitaire'),
 'BILAN': ('R','EI B','bilan de conduite'),
 'BEABI': ('R','EI B','bilan de conduite boîte auto (variante BEA)'),
 'QSB':   ('C','QSB','moto questions spéciales bilan — pas d\'équivalent'),
 'ENVEL': ('C','ENVE','enveloppe permis — ou réutiliser EP (édition permis) selon usage, à valider'),
 'LMAX':  ('C','LMAX','enveloppe lettre max permis'),
 'REDEV': ('R','RETG',''),
 'REMIS': ('R','RCOM','réduction geste commercial'),
 'PROMO': ('R','RCOM','réduction promotion'),
 'RCHQP': ('R','REM','réduction chèque passeport'),
 'ARRON': ('R','DIV','arrondi 0,01'),
 'BURO':  ('R','DIV','commerciale'),
 'FRLSI': ('R','DIV','loisir club frais'),
 'FRRES': ('C','FRRE','frais de restaurant'),
 'PERTE': ('R','PEP',''),
 'PROFI': ('R','PEP',''),
 'FRBQ':  ('C','FRBQ','frais de banque'),
 'VM':    ('R','_VM',''),
 'CASQU': ('R','CASQ',''),
 'GANTS': ('R','GTS',''),
 'SR':    ('C','SR','intervention sécurité routière HT'),
 'INTAA': ('C','INTA','intervention autre agence HT'),
 'INTMO': ('C','INTM','intervention moniteur (facturation interne IFP)'),
 'INTNS': ('C','INTN','intervention non salarié (facturation interne IFP)'),
 'SALLE': ('C','SALL','location salle (facturation interne IFP)'),
 'PREPS': ('C','SALL','préparation salle (facturation interne IFP)'),
 'MSRE':  ('R','MSRE',''),
 'FPMSR': ('R','MSRE','IFP.E'),
 'OUTMS': ('C','OUTM','outils MSRE (facturation interne)'),
 'FPOUT': ('C','OUTM','IFP.E'),
 'TAXI':  ('C','TAXI','intervention taxi (facturation interne)'),
 'MSM':   ('C','MSM','intervention MSM (facturation interne)'),
 'EB':    ('C','EB','intervention EB (facturation interne)'),
 'BPK':   ('C','BPK','intervention BPK mono (facturation interne)'),
 'BPKBA': ('C','BPK','BPK BAFM'),
 'ETGFP': ('C','ETGF','intervention ETG FP'),
 'COIFP': ('C','COIF','code IFP'),
 'VOIT':  ('R','LOC','location voiture (facturation interne)'),
 'XVOIT': ('R','LOC','variante EXO'),
 'VBPK':  ('R','LOC','location voiture titre pro'),
 'LOCMA': ('R','LOC','location Renault Master'),
 'LOCMO': ('R','LOC','location motos'),
 'FPLP':  ('R','LOC','location piste 1/2 j IFP.E'),
 'FPLV':  ('R','LOC','location voiture 1/2 j IFP.E'),
 'PAP':   ('R','PAP',''),
 'PAPBA': ('R','PAP','intervention PAP BAFM'),
 'LSFPE': ('C','LSFP','location salle 1/2 j IFP.E'),
 'IFMON': ('C','IFMN','intervention moniteur 1/2 j IFP.E'),
 'ACM':   ('C','ACM','journée prévention ACM'),
 'RR':    ('C','RR','journée risques routiers'),
 'POSTP': ('C','POST','formation 7h post-permis'),
 'QS':    ('C','QS','moto questions spéciales'),
 'PREFM': ('C','PREF','moto préformation 2h'),
 'PREPA': ('C','PREP','moto prépa examen'),
 'BOITC': ('C','BOIT','code application'),
 'LIVRE': ('C','LIVR','livre de code'),
 'REPOR': ('R','DIV','frais divers'),
 'CBSR1': ('R','LCC','circulation AM 1'),
 'CBSR2': ('R','LCC','circulation AM 2'),
 'PF':    ('R','PIST','piste forfaitaire'),
 'EVALA': ('R','EI','évaluation moto'),
 'XEVAL': ('R','EI','variante EXO'),
 'FI125': ('R','ADMI','frais inscription moto'),
 'LS':    ('C','SALL','location salle'),
 'LP':    ('R','LOC','location piste'),
 'ENUM':  ('C','ENUM','prestations numériques'),
 'MALAD': ('R','_MAL',''),
 'CP':    ('R','_CP',''),
 'CPART': ('R','_WPA','chômage partiel'),
 'REPOS': ('R','_REC',''),
 'REPO7': ('R','_REC',''),
 'ABS':   ('R','_ABS',''),
 'REUNI': ('R','_REU',''),
 'RAMAS': ('R','_TEA','ramassage navette'),
 'NAVET': ('R','_TEA','navette'),
 'ENTR':  ('C','_ENT','entretien — pas d\'équivalent gp3301'),
 'FOREX': ('R','_FOR','formation externe'),
 'FORMA': ('R','_FOR','formation CESR'),
 'RESAH': ('C','_RES','réservation plage horaire'),
}

# ---------------------------------------------------------------- correspondances permis/filières/familles
# type_permis LP → (idpermis, idfiliere, famille, commentaire)
TP_MAP = {
 'B':      (5, 22, '52', ''),
 'AAC':    (5, 1,  '52', 'permis B en AAC (cf. modeles gp3301 « permis B (AAC) »)'),
 'BEA':    (6, 22, '53', 'filière selon conduite_aac (→1) / conduite_supervisée (→2) du contrat'),
 'BSR':    (1, 20, '26', 'AM cyclomoteur (quadricycle → filière 21 si distinguable, sinon 20)'),
 'A':      (3, 22, '65', '⚠ gp3301 n\'a pas de « Permis A » : proposé A2(3) — à valider'),
 'A2':     (3, 22, '65', ''),
 'A1':     (2, 22, '61', ''),
 'PAP':    (20, 28, '52', 'stage récupération de points — famille 52 proposée (à valider)'),
 'SR':     (19, 29, '35', 'MSRE / mobilité'),
 'F125':   (13, 22, '67', 'passerelle 125 cm³ (cf. modele gp3301 304, idpermis 13)'),
 'AAC_B78':(15, 22, '55', 'régularisation boîte auto → mécanique (cf. modele 306, idpermis 15)'),
 'B1':     (4, 22, '59', ''),
 'BE':     (8, 22, '57', ''),
 '':       (99, 22, '99', 'non renseigné'),
}

# ---------------------------------------------------------------- TVA / natures / règlements
TVA_MAP = {'0':'000','1':'000','2':'196','3':'505','4':'206'}   # id_tva LP → code gp3301
REG_MAP = {  # Id_reglement LP → (lettre reglts.type gp3301, commentaire)
 '1':('C','CHQ'), '2':('B','CARTE BLEUE'), '3':('E','ESPECES'), '4':('I','IMPAYES'),
 '5':('E','Acpt FF ESP → E (acompte espèces)'), '6':('R','REMBOURSEMENT'), '7':('V','VIREMENT'),
 '8':('I','CONTENTIEUX → I (impayé), à valider'), '9':('B','Acpt FF CB'), '10':('C','Acpt FF CHQ'),
 '11':('','SOLDE FF → « Autres » (mode réel inconnu en gp3301)'), '12':('C','CHQ 1 MOIS'),
 '13':('C','CHQ 2 MOIS'), '14':('C','CHQ 3 MOIS'), '15':('','REGULARISATION → « Autres », à valider'),
 '16':('C','CHQ stage'), '17':('B','CARTE BLEUE stage'), '18':('E','ESPECES stage'),
 '19':('E','Acpt FF ESP stage'), '20':('B','Acpt FF CB stage'), '21':('C','Acpt FF CHQ stage'),
 '22':('','SOLDE FF stage → « Autres »'), '23':('C','CHQ 1 MOIS stage'), '24':('C','CHQ 2 MOIS stage'),
 '25':('C','CHQ 3 MOIS stage'), '26':('B','CB INTERNET'), '27':('V','VIREMENT CPF EDOF'),
}
NATURES_NOTES = [
 ('prospect = 1', 2, 'Prospect'),
 ('annulation_permis = 1', 16, 'Abandon de formation'),
 ('conduite supervisée (contrat)', 11, 'Conduite supervisée'),
 ('défaut', 1, 'Elève'),
]

# ---------------------------------------------------------------- génération du classeur
def sheet(wb, title, headers, rows, widths=None):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='4472C4')
        c.alignment = Alignment(vertical='top')
    for r in rows: ws.append(r)
    if widths:
        for i, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A2'
    return ws

wb = Workbook(); wb.remove(wb.active)

# --- 01-Agences
rows = []
with open(os.path.join(LP,'Agences.csv'), encoding='utf-8-sig') as f:
    for r in csv.DictReader(f, delimiter=';'):
        rows.append([r['id_agence'], r['num_agence'], r['nom'], r['nom_public'], r['num_siren'],
                     r['num_agreement'], r['adr1'], r['code_postal'], r['ville'], r['tel'],
                     r['iban_bq_p1e'], r['date_fin_activite'][:10] or '(active)',
                     'AGENCE FERMEE' if r['date_fin_activite'] else ''])
sheet(wb, '01-Agences', ['id_agence LP','code gp3301','nom','nom_public','siret','agrément','adresse','CP','ville','tel','IBAN','fermée le','remarque'], rows,
      widths=[10,11,24,20,13,14,30,7,16,12,32,11,18])

# --- 02-Produits
rows = []
with open(os.path.join(LP,'Produits.csv'), encoding='utf-8-sig') as f:
    for r in csv.DictReader(f, delimiter=';'):
        code = r['lib_court']; d, tgt, note = PROD_MAP.get(code, ('?','?','⚠ A COMPLETER'))
        rows.append([r['id_produit'], code, r['libelle'], r['type_produit'],
                     'RÉUTILISER' if d=='R' else 'CRÉER', tgt,
                     GP_PROD_NOMS.get(tgt,'') if d=='R' else '', note])
sheet(wb, '02-Produits', ['id LP','code LP','libellé LP','type LP','décision','code gp3301','libellé gp3301 (si réutilisé)','commentaire'], rows,
      widths=[7,8,38,8,13,11,34,52])

# --- 03-Permis / 04-Filieres / 05-Familles (7.10)
cnt = {}
with open(os.path.join(LP,'contrat.csv'), encoding='utf-8-sig') as f:
    for r in csv.DictReader(f, delimiter=';'): cnt[r['type_permis']] = cnt.get(r['type_permis'],0)+1
rows_p = rows_f = rows_fa = []
for tp in sorted(cnt, key=lambda k:-cnt[k]):
    idp, idf, fam, note = TP_MAP.get(tp, (99,22,'99','⚠ A COMPLETER'))
    rows_p.append([tp, cnt[tp], idp, GP_PERMIS[idp], note])
    rows_f.append([tp, cnt[tp], idf, GP_FILIERES[idf], note])
    rows_fa.append([tp, cnt[tp], fam, GP_FAMILLES[fam], note])
sheet(wb, '03-Permis', ['type_permis LP','nb contrats','idpermis gp3301','libellé','commentaire'], rows_p, widths=[12,11,14,26,62])
sheet(wb, '04-Filieres', ['type_permis LP','nb contrats','idfiliere gp3301','libellé','commentaire'], rows_f, widths=[12,11,14,22,62])
sheet(wb, '05-Familles', ['type_permis LP','nb contrats','code famille gp3301','libellé','commentaire'], rows_fa, widths=[12,11,14,26,62])

# --- 06-TVA
rows = [[k, v, GP_TVA[v], {'1':'0 %','2':'19,6 %','3':'5,5 %','4':'20,6 %'}.get(k,'')]
        for k, v in sorted(TVA_MAP.items())]
sheet(wb, '06-TVA', ['id_tva LP','code tva gp3301','libellé','taux LP'], rows, widths=[10,15,26,10])

# --- 07-Natures
sheet(wb, '07-Natures', ['règle LogePlan','idnature gp3301','libellé'], NATURES_NOTES, widths=[38,15,26])

# --- 08-Reglements
rows = []
with open(os.path.join(LP,'Reglement.csv'), encoding='utf-8-sig') as f:
    for r in csv.DictReader(f, delimiter=';'):
        t, note = REG_MAP.get(r['Id_reglement'], ('?','⚠ A COMPLETER'))
        rows.append([r['Id_reglement'], r['libelle_reglement'],
                     {'C':'Chèque/CCP','B':'CB','E':'Espèces','I':'Impayé','V':'Virement','R':'Remboursement','':'Autres'}.get(t,t),
                     t, note])
sheet(wb, '08-Reglements', ['Id_reglement LP','libellé LP','signification gp3301','reglts.type','commentaire'], rows,
      widths=[14,26,22,12,50])

wb.save(OUT)
print('OK →', OUT)
print('Contrôle collisions codes produits à créer :')
used = set(GP_CODES)
for code, (d, tgt, note) in sorted(PROD_MAP.items()):
    if d == 'C' and tgt in used: print('  COLLISION:', code, '→', tgt)
print('(rien = aucune collision)')
