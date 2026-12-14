# =============================================================================
#  snap7_com.py — Communication entre le PC (Python) et l'automate Siemens
# -----------------------------------------------------------------------------
#  Ce module lit et écrit des bits dans le DB2 de l'automate grâce à la
#  bibliothèque snap7. Il sert de "boîte aux lettres" entre l'automate et
#  le programme des robots (drinky.py).
#
#  Plan des bits utilisés dans le DB2 :
#     DB2.DBX0.4  -> demande_r1  (automate -> Python) : lancer la séquence A/B
#     DB2.DBX0.5  -> demande_r2  (automate -> Python) : lancer la séquence C
#     DB2.DBX0.7  -> acquit_r1   (Python -> automate) : séquence A/B terminée
#     DB2.DBX1.0  -> acquit_r2   (Python -> automate) : séquence C terminée
#
#  Rappel : pour que snap7 puisse accéder au DB2, le DB doit être en
#  "accès non optimisé" et l'accès PUT/GET doit être autorisé dans TIA Portal.
# =============================================================================

import snap7

# Création du client snap7 et connexion à l'automate.
# Paramètres de connect() : adresse IP, rack (0), slot (1).
# ⚠️ Cette connexion se fait dès que le module est importé par drinky.py,
#    et elle n'est jamais fermée (pas de plc.disconnect()).
plc = snap7.client.Client()
plc.connect('10.216.70.5', 0, 1) #adresse IP de l'automate


def demande_r1():
    """Lit le bit DB2.DBX0.4 : renvoie True si l'automate demande la séquence A/B."""
    # Où trouver le bit à lire et à écrire
    mon_db = 2       # numéro du bloc de données (DB2)
    mon_octet = 0    # octet n°0 du DB
    mon_bit = 4      # bit n°4 de cet octet -> DB2.DBX0.4
    # Lecture du bit

    # db_read(numéro du DB, octet de départ, nombre d'octets à lire)
    octet = plc.db_read(mon_db, mon_octet, 1)    # lecture de l'octet
    # get_bool(données lues, position de l'octet dans ces données, numéro du bit)
    # ⚠️ La variable porte le même nom que la fonction : ça marche,
    #    mais ça prête à confusion (un nom comme "valeur" serait plus clair).
    demande_r1 = snap7.util.get_bool(octet,0,mon_bit)
    print("la valeur du bit {} de l'octet {} du DB {} est :{}".format("demande_r1", mon_octet, mon_db, demande_r1))
    return(demande_r1)


def demande_r2():
    """Lit le bit DB2.DBX0.5 : renvoie True si l'automate demande la séquence C."""
    # Où trouver le bit à lire et à écrire
    mon_db = 2
    mon_octet = 0
    mon_bit = 5      # -> DB2.DBX0.5
    # Lecture du bit

    octet = plc.db_read(mon_db, mon_octet, 1)    # lecture de l'octet
    demande_r2 = snap7.util.get_bool(octet,0,mon_bit)
    # ⚠️ Erreur dans le print : il affiche "demande_r1" (la fonction du dessus)
    #    au lieu de "demande_r2". Résultat affiché : <function demande_r1 ...>
    print("la valeur du bit {} de l'octet {} du DB {} est :{}".format("demande_r2", mon_octet, mon_db, demande_r1))
    return(demande_r2)


def acquit_r1(valeur=True):
    """Écrit le bit DB2.DBX0.7 pour dire à l'automate que la séquence A/B est finie."""
    mon_db = 2
    mon_octet = 0
    mon_bit = 7      # -> DB2.DBX0.7
    # ecriture du bit

    # On ne peut pas écrire un seul bit directement : on lit l'octet entier,
    # on modifie le bit voulu, puis on réécrit l'octet complet.
    # ⚠️ L'octet 0 contient aussi demande_r1 et demande_r2. Si l'automate
    #    change l'un d'eux entre la lecture et l'écriture, Python l'écrase
    #    avec l'ancienne valeur (risque faible, mais il existe).
    octet = plc.db_read(mon_db, mon_octet, 1)    # lecture de l'octet
    # ⚠️ GROS BUG : on écrit toujours True, le paramètre "valeur" est ignoré.
    #    acquit_r1(False) remet donc le bit à 1 au lieu de 0.
    #    Il faudrait : snap7.util.set_bool(octet, 0, mon_bit, valeur)
    snap7.util.set_bool(octet,0,mon_bit,True)
    plc.db_write(mon_db, mon_octet, octet)        # réécriture de l'octet dans l'automate


    #acquit_r1 = snap7.util.get_bool(octet,0,mon_bit)
    #print("la valeur du bit {} de l'octet {} du DB {} est :{}".format("demande_r1", mon_octet, mon_db, demande_r1))
    # La fonction renvoie simplement la valeur reçue en paramètre
    # (et non la valeur réellement écrite dans l'automate).
    return(valeur)


def acquit_r2(valeur=True):
    """Écrit le bit DB2.DBX1.0 pour dire à l'automate que la séquence C est finie."""
    mon_db = 2
    mon_octet = 1    # attention : ici c'est l'octet n°1
    mon_bit = 0      # -> DB2.DBX1.0
    # ecriture du bit

    octet = plc.db_read(mon_db, mon_octet, 1)    # lecture de l'octet
    # ⚠️ Même bug que acquit_r1 : toujours True, "valeur" est ignoré.
    snap7.util.set_bool(octet,0,mon_bit,True)
    plc.db_write(mon_db, mon_octet, octet)


    #acquit_r1 = snap7.util.get_bool(octet,0,mon_bit)
    #print("la valeur du bit {} de l'octet {} du DB {} est :{}".format("demande_r1", mon_octet, mon_db, demande_r1))
    return(valeur)

# --- Anciennes lignes de test laissées en commentaire ---
#snap7.util.set_bool(reading, 0, mon_bit, valeur_bit) # écriture du bit
#snap7.util.set_bool(reading,0,bit_offset,value)
#plc.db_write(mon_db, mon_octet, reading)
#print("le bit {} de l'octet {} du DB {} a été mis à :{}".format(mon_bit, mon_octet, mon_db, valeur_bit))


def __main():
    """Petit test : met l'acquit r1 à 1 et affiche la valeur renvoyée."""
    print("la demande de r1  vaut :{}".format(acquit_r1()))

# ⚠️ GROS BUG : cet appel s'exécute aussi quand drinky.py fait "import snap7_com".
#    L'acquit r1 passe donc à 1 dès le démarrage du programme des robots.
#    Il faudrait écrire :
#        if __name__ == "__main__":
#            __main()
#    pour que le test ne se lance que si on exécute ce fichier directement.
__main()
