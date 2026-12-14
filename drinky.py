# =============================================================================
#  drinky.py — Programme principal de DRINKY
# -----------------------------------------------------------------------------
#  Pilote deux robots Niryo (A et B) selon les demandes de l'automate :
#    - demande_r1 -> séquence A/B : les deux robots travaillent ensemble
#                    (A amène le verre, puis B le reprend et le dépose)
#    - demande_r2 -> séquence C   : le robot B seul apporte "un extra"
#  Après chaque séquence, un handshake (poignée de main) avec l'automate
#  confirme que le travail est terminé.
# =============================================================================

import threading                 # pour faire tourner les deux robots en même temps
import time                      # pour les pauses (time.sleep)
from pyniryo2 import *           # bibliothèque des robots Niryo (NiryoRobot, ...)
# ⚠️ À vérifier : dans Cleany, "Language" était importé à part avec
#    "from pyniryo2.sound import Language". S'il n'est pas fourni par
#    "import *", chaque robot.sound.say(...) plantera.
import snap7_com                 # notre module de communication avec l'automate
                                 # ⚠️ son import lance aussi __main() (voir snap7_com.py)

# --- Adresses IP des deux robots ---
IP_A = "10.216.30.3"
IP_B = "10.216.30.2"  # Adresse IP du robot physique ou simulé

# Connect to robot & calibrate
# ⚠️ Le commentaire parle de calibrer, mais aucun calibrate_auto() ni
#    update_tool() n'est appelé dans le programme.

# --- Poses du bras : [x, y, z, roll, pitch, yaw] ---
# x, y, z en mètres ; roll, pitch, yaw (orientation de la pince) en radians.
# Les poses qui finissent par "H" (Haut) sont 10 cm au-dessus de la pose
# correspondante : on passe par là pour arriver et repartir à la verticale.
poseBase = [0.140,-0.000,0.203,0,0.757,-0.001]                 # position de repos
poseV = [0.223,-0.219,0.074,-0.009,0.040,-0.043] # x=0.318     # V : prise du verre (robot A)
poseV1 =[0.147,-0.219,0.081,-0.044,0.094,-0.036]               # approche du verre, en reculé
poseVH =[0.147,-0.219,0.181,-0.044,0.094,-0.036]               # au-dessus de l'approche
poseM = [0.223,-0.079,0.074,-0.009,0.040,-0.043]               # M : point intermédiaire (même hauteur que V)
poseC = [0.315,0.060,0.111,0.025,0.029,1.594]                  # C : dépose du verre par A
poseCH = [0.315,0.060,0.211,0.025,0.029,1.594]
poseD = [0.2542,-0.1368,0.1070,-0.053,0.014,-0.952]            # D : prise du verre par B
poseDH =[0.2542,-0.1368,0.2070,-0.053,0.014,-0.952]
poseE = [0.2491,0.0653,0.1412,-0.056,0.027,0.003]              # E : dépose finale par B
poseEH =[0.2491,0.0653,0.2412,-0.056,0.027,0.003]
poseJ = [0.2641,-0.2305,0.2095,2.996,1.205,2.990]              # J : prise de "l'extra" (séquence C)
poseJH =[0.2641,-0.2305,0.3095,2.996,1.205,2.990]
poseE1 =[0.3417,0.0229,0.2298,-2.547,1.549,-0.976]             # E1 : dépose de l'extra
poseE1H =[0.3417,0.0229,0.3298,-2.547,1.549,-0.976]

# --- Outils de synchronisation entre les deux threads (robots A et B) ---
# Barrier(2) : chaque robot attend à la barrière jusqu'à ce que les DEUX y
# soient arrivés, puis ils repartent ensemble. Si ça dure plus que le
# timeout (en secondes), une erreur est levée.
barrier = threading.Barrier(2, timeout=60)        # départ commun des deux robots
barrier_fin = threading.Barrier(2, timeout= 300)  # fin commune (message de remerciement)
# Event : un "drapeau" partagé que l'on peut lever (set), baisser (clear),
# tester (is_set) ou attendre (wait).
a_a_fini = threading.Event()   # levé quand le robot A a posé le verre en C
erreur = threading.Event()     # levé si un des robots a rencontré une erreur


def programme_A(robot):
    """Séquence du robot A : prend le verre en V et le pose en C."""
    robot.sound.set_volume(200)
    robot.led_ring.solid([255,0,0])          # anneau LED en rouge = en cours

    barrier.wait()                            # attend que le robot B soit prêt aussi
    robot.sound.say("Initialisation de la séquence",Language.FRENCH)

    robot.tool.release_with_tool()            # ouvre la pince
    robot.arm.move_pose(poseVH)               # au-dessus de la zone du verre
    robot.arm.move_pose(poseV1)               # descend devant le verre
    robot.arm.move_pose(poseV)                # avance jusqu'au verre
    robot.tool.grasp_with_tool()              # ferme la pince : verre attrapé
    robot.arm.move_pose(poseM)                # fait glisser le verre jusqu'en M (même hauteur)
    robot.arm.move_pose(poseCH)               # monte au-dessus de C
    robot.arm.move_pose(poseC)                # descend en C
    robot.tool.release_with_tool()            # lâche le verre
    robot.arm.move_pose(poseCH)               # remonte
    robot.arm.move_pose(poseBase)             # retour au repos

    a_a_fini.set()                            # prévient le robot B : "j'ai fini, à toi"

    barrier_fin.wait()                        # attend que B ait fini aussi
    robot.led_ring.solid([0,255,0])           # LED verte = terminé
    robot.sound.say("Merci d'avoir utilisé Drinky",Language.FRENCH)


def programme_B(robot):
    """Séquence du robot B : attend A, puis prend le verre en D et le pose en E."""
    robot.sound.set_volume(200)
    robot.led_ring.solid([255,0,0])

    barrier.wait()                            # attend que le robot A soit prêt aussi
    robot.sound.say("Initialisation de la séquence",Language.FRENCH)


    # Attend que le robot A ait posé le verre (5 minutes maximum).
    # ⚠️ wait() renvoie False si les 5 minutes sont écoulées, mais ce résultat
    #    n'est pas testé : B partirait quand même chercher un verre absent.
    a_a_fini.wait(timeout=300)
    if erreur.is_set():                       # si A a planté, B s'arrête
        robot.sound.say("Erreur détecté",Language.FRENCH)
        return

    time.sleep(1)                             # petite pause de sécurité (A s'éloigne)
    robot.tool.release_with_tool()            # ouvre la pince
    robot.arm.move_pose(poseDH)               # au-dessus de D
    robot.arm.move_linear_pose(poseD)         # descend en ligne droite sur le verre
    robot.tool.grasp_with_tool()              # attrape le verre
    robot.arm.move_pose(poseDH)               # remonte
    robot.arm.move_linear_pose(poseEH)        # va au-dessus de E en ligne droite
    robot.arm.move_linear_pose(poseE)         # descend en E
    robot.tool.release_with_tool()            # lâche le verre
    robot.arm.move_pose(poseEH)               # remonte
    robot.arm.move_pose(poseBase)             # retour au repos
    robot.led_ring.solid([0,255,0])           # ⚠️ inutile : refait juste après barrier_fin

    barrier_fin.wait()                        # attend que A soit aussi à la fin
    robot.led_ring.solid([0,255,0])
    robot.sound.say("Merci d'avoir utilisé Drinky",Language.FRENCH)


def programme_C(robot):
        """Séquence "extra" (robot B seul) : prend l'objet en J et le pose en E1."""
        # (le corps de la fonction est indenté avec 8 espaces au lieu de 4 :
        #  ça marche, mais c'est différent du reste du fichier)
        robot.led_ring.solid([254,0,169])     # LED rose
        robot.sound.say("Et un extra pour la route.",Language.FRENCH)
        robot.arm.move_pose(poseJH)           # au-dessus de J
        robot.arm.move_pose(poseJ)            # descend en J
        robot.tool.grasp_with_tool()          # attrape l'extra
        # ⚠️ Pas de release_with_tool() avant de descendre : si la pince était
        #    restée fermée, elle ne pourrait pas attraper l'objet.
        robot.arm.move_pose(poseJH)           # remonte
        robot.arm.move_pose(poseE1H)          # au-dessus de E1
        robot.arm.move_pose(poseE1)           # descend en E1
        robot.tool.release_with_tool()        # lâche l'extra
        robot.arm.move_pose(poseE1H)          # remonte
        robot.arm.move_pose(poseBase)         # retour au repos
        robot.led_ring.solid([0,255,0])       # LED verte = terminé
        robot.sound.say("Merci de votre soutient.",Language.FRENCH)  # ⚠️ "soutien" sans t


def lancer(programme, robot, nom):
    """Exécute un programme de robot en attrapant les erreurs.

    Si une erreur arrive, on lève le drapeau "erreur" et on débloque
    tout ce qui attend (barrières, a_a_fini) pour que l'autre robot ne
    reste pas coincé indéfiniment.
    """
    try:
        programme(robot)
    except Exception as e:
        # ⚠️ L'erreur "e" n'est jamais affichée : on ne sait pas ce qui a planté.
        #    Un print(nom, e) ici aiderait beaucoup (le paramètre "nom" ne sert pas).
        erreur.set()
        barrier.abort()          # débloque le robot qui attendrait à "barrier"
        barrier_fin.abort()      # idem pour "barrier_fin"
        a_a_fini.set()           # débloque le robot B s'il attend A
        try:
            robot.sound.say("Erreur détecté",Language.FRENCH)
        except Exception:
            pass                 # si même la parole échoue, on ignore


# =============================================================================
#  PROGRAMME PRINCIPAL
# =============================================================================

# Connexion aux deux robots
# ⚠️ Fait en dehors du try : si robot_b échoue, robot_a n'est jamais fermé.
robot_a = NiryoRobot(IP_A)
robot_b = NiryoRobot(IP_B)
ab_ok = False    # ⚠️ variable mise à jour mais jamais utilisée
try:
    while True:                                   # boucle infinie : on surveille l'automate
        # ---------- Demande n°1 : séquence A/B ----------
        if snap7_com.demande_r1():
            # Remise à zéro des outils de synchronisation avant une nouvelle séquence
            erreur.clear()
            a_a_fini.clear()
            barrier.reset()
            barrier_fin.reset()
            # Création d'un thread par robot pour qu'ils travaillent en parallèle
            t_a = threading.Thread(target=lancer, args=(programme_A, robot_a, "A"))
            t_b = threading.Thread(target=lancer, args=(programme_B, robot_b, "B"))
            t_a.start()          # démarre le robot A
            t_b.start()          # démarre le robot B
            t_a.join()           # attend la fin du robot A
            t_b.join()           # attend la fin du robot B

            if erreur.is_set():  # en cas d'erreur, on arrête tout le programme
                print("Erreur pendant A/B : arret")
                break
            ab_ok = True

            # Handshake avec l'automate :
            #   1) on met l'acquit à 1     -> "j'ai fini"
            #   2) on attend que l'automate remette la demande à 0
            #   3) on remet l'acquit à 0   -> prêt pour la prochaine fois
            # ⚠️ À cause du bug dans snap7_com.acquit_r1, l'étape 3 remet
            #    en réalité l'acquit à 1.
            snap7_com.acquit_r1(True)
            while snap7_com.demande_r1():
                time.sleep(0.5)
            snap7_com.acquit_r1(False)

        # ---------- Demande n°2 : séquence C (extra) ----------
        elif snap7_com.demande_r2() :
            lancer(programme_C, robot_b, "C")     # ici pas de thread : un seul robot
            if erreur.is_set():
                print("Erreur pendant C : arret")
                break
            ab_ok = False

            # Même handshake que pour la demande n°1 (même bug sur acquit_r2)
            snap7_com.acquit_r2(True)
            while snap7_com.demande_r2():
                time.sleep(0.5)
            snap7_com.acquit_r2(False)

        # ---------- Aucune demande ----------
        else:
            time.sleep(0.5)                       # on attend un peu avant de relire
finally:
    # Exécuté quoi qu'il arrive (fin normale, erreur ou Ctrl+C) :
    # on libère proprement la connexion aux deux robots.
    robot_a.end()
    robot_b.end()
