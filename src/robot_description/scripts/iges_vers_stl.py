# Conversion du modèle CAD Yahboom (IGES) en meshes STL pour robot_description.
#
# Usage (FreeCAD en ligne de commande, sans interface) :
#   freecad.cmd src/robot_description/scripts/iges_vers_stl.py
#
# Le script :
#   1. importe l'IGES (surfaces seules, pas de solides) ;
#   2. repère les pièces de chaque roue motrice (pneu, moyeu, bout d'axe) d'après leur position ;
#   3. place le modèle dans le repère base_link : origine au milieu de l'axe des roues motrices,
#      x vers les roues folles, y à gauche, z vers le haut ;
#   4. maille finement (aucune réduction du nombre de triangles) ;
#   5. écrit des STL binaires en mètres, en double face : les surfaces de l'IGES ne sont pas
#      orientées de façon cohérente, et Gazebo n'affiche que l'avant des faces.
#
# Repère du fichier IGES (mm) : x latéral (x > 0 = gauche), y vers le haut, z vers l'avant.

import os
import struct

import FreeCAD as App
import MeshPart
import Part

# Dans le snap FreeCAD, ~ pointe vers ~/snap/freecad/<version> : on prend le vrai dossier personnel.
MAISON = os.environ.get('SNAP_REAL_HOME', os.path.expanduser('~'))
IGES = os.path.join(MAISON, 'Téléchargements',
                    'Guosai car V2 two-wheel drive L-type 520 motor.IGS')
# Dossier de sortie : la variable d'environnement SORTIE_STL permet d'écrire ailleurs pour tester.
SORTIE = os.environ.get('SORTIE_STL', os.path.join(
    MAISON, 'Bureau/autonomous_mobile_robot/src/robot_description/meshes'))

DEFLEXION_LINEAIRE = 0.1    # mm : écart maximal entre le maillage et la surface
DEFLEXION_ANGULAIRE = 0.3   # rad


def ecrire_stl_double_face(mesh, chemin):
    """STL binaire où chaque triangle est écrit deux fois, dans les deux sens."""
    points, facettes = mesh.Topology
    blocs = [b'double face, genere depuis FreeCAD'.ljust(80, b' '),
             struct.pack('<I', 2 * len(facettes))]
    for i, j, k in facettes:
        a, b, c = points[i], points[j], points[k]
        n = (b - a).cross(c - a)
        if n.Length > 0:
            n.normalize()
        sa, sb, sc = (struct.pack('<3f', p.x, p.y, p.z) for p in (a, b, c))
        blocs.append(struct.pack('<3f', n.x, n.y, n.z) + sa + sb + sc + b'\0\0')
        blocs.append(struct.pack('<3f', -n.x, -n.y, -n.z) + sa + sc + sb + b'\0\0')
    with open(chemin, 'wb') as f:
        f.write(b''.join(blocs))


def boite(objet):
    """Boîte englobante exacte. Sans interface, Shape.BoundBox est celle des points de contrôle
    des surfaces, bien trop grande (98 mm au lieu de 67 pour un pneu)."""
    return objet.Shape.optimalBoundingBox()


def main():
    doc = App.newDocument('conversion')
    Part.insert(IGES, doc.Name)
    objets = [o for o in doc.Objects if hasattr(o, 'Shape') and not o.Shape.isNull()]
    bb = {o.Name: boite(o) for o in objets}

    # Pneus : les deux plus grosses pièces situées à l'extérieur (|x| > 46 mm)
    # et pas plus hautes qu'une roue (exclut les entretoises verticales).
    exterieur = [o for o in objets
                 if abs(bb[o.Name].Center.x) > 46 and bb[o.Name].YLength < 70]
    pneus = sorted(exterieur, key=lambda o: bb[o.Name].DiagonalLength)[-2:]
    pneu_g, pneu_d = sorted(pneus, key=lambda o: -bb[o.Name].Center.x)
    cg, cd = bb[pneu_g.Name].Center, bb[pneu_d.Name].Center

    # Pièces de roue : celles centrées sur l'axe du pneu (moyeu, bout d'axe), côté extérieur.
    def sur_l_axe(o, c):
        centre = bb[o.Name].Center
        return (abs(centre.y - c.y) < 1 and abs(centre.z - c.z) < 1
                and centre.x * c.x > 0 and abs(centre.x) > 40)

    roue_g = [o for o in objets if sur_l_axe(o, cg)]
    roue_d = [o for o in objets if sur_l_axe(o, cd)]
    chassis = [o for o in objets if o not in roue_g + roue_d]

    origine = (cg + cd) * 0.5
    print(f'pieces : {len(objets)} (roue gauche {len(roue_g)}, roue droite {len(roue_d)}, '
          f'chassis {len(chassis)})')
    print(f'centres des roues (mm) : {cg}, {cd}')
    print(f'entraxe {abs(cg.x - cd.x):.1f} mm, rayon {bb[pneu_g.Name].YLength / 2:.2f} mm')

    # Repère IGES -> ROS : x_ros = z, y_ros = x, z_ros = y (rotation, pas de miroir),
    # puis mm -> m.
    rotation = App.Matrix(0, 0, 1, 0,
                          1, 0, 0, 0,
                          0, 1, 0, 0,
                          0, 0, 0, 1)
    echelle = App.Matrix()
    echelle.scale(0.001, 0.001, 0.001)

    # Le châssis est centré sur le milieu de l'axe, chaque roue sur son propre centre.
    for nom, pieces, centre in (('chassis', chassis, origine),
                                ('wheel_left', roue_g, cg),
                                ('wheel_right', roue_d, cd)):
        mesh = MeshPart.meshFromShape(Shape=Part.makeCompound([o.Shape for o in pieces]),
                                      LinearDeflection=DEFLEXION_LINEAIRE,
                                      AngularDeflection=DEFLEXION_ANGULAIRE,
                                      Relative=False)
        mesh.translate(-centre.x, -centre.y, -centre.z)
        mesh.transform(rotation)
        mesh.transform(echelle)
        chemin = os.path.join(SORTIE, nom + '.stl')
        ecrire_stl_double_face(mesh, chemin)
        print(f'{nom}: {2 * mesh.CountFacets} triangles, {mesh.BoundBox} -> {chemin}')

    App.closeDocument(doc.Name)


main()
