# Robot mobile autonome (ROS 2 Lyrical)

Robot différentiel à 2 roues motrices, simulé dans Gazebo, avec EKF (odométrie + IMU), SLAM (`slam_toolbox`) et navigation (Nav2). Le même dossier `robot_bringup` servira plus tard pour le vrai robot (Raspberry Pi 5).

- Système : Ubuntu 26.04, ROS 2 **Lyrical**, Gazebo **Jetty**
- Workspace : `~/Bureau/autonomous_mobile_robot` (le dossier qui **contient** `src/`)

## Règle d'or : à chaque nouveau terminal

Aucun environnement Python ne doit être actif (pas de `(vision)` ni de `(ros_vision)` au début de la ligne ; sinon `deactivate`). Puis, dans cet ordre :

```bash
source /opt/ros/lyrical/setup.bash
cd ~/Bureau/autonomous_mobile_robot
source install/setup.bash
```

Vérification : `echo $ROS_DISTRO` doit afficher `lyrical`.

Si un nœud ou un paquet est introuvable, c'est presque toujours qu'un de ces `source` a été oublié, ou que `colcon build` n'a pas été relancé après un ajout de fichier.

Raccourci facultatif, à ajouter à la fin de `~/.bashrc` (puis `source ~/.bashrc`) :

```bash
alias rosws='source /opt/ros/lyrical/setup.bash && source ~/Bureau/autonomous_mobile_robot/install/setup.bash'
```

Je ne mets pas `source` directement dans `.bashrc` : ROS modifie des variables Python qui peuvent perturber les environnements virtuels (PyTorch).

## Structure

```
autonomous_mobile_robot/
├── src/
│   ├── robot_description/   modèle du robot (urdf/xacro, meshes STL), launch d'affichage
│   ├── robot_gazebo/        monde Gazebo, pont ROS/Gazebo, lancement de la simulation
│   └── robot_bringup/       lancements et configs : EKF, SLAM, Nav2, cartes
├── build/  install/  log/   générés par colcon (ignorés par Git)
└── README.md
```

Les premiers essais (`mon_paquet` : talker/listener, caméra, détection) sont dans un workspace séparé, `~/Bureau/ros2_ws`.

Dans `robot_bringup/` :

| Dossier | Contenu |
|---|---|
| `launch/sim.launch.py` | simulation + EKF + SLAM + RViz (cartographie) |
| `launch/navigation.launch.py` | simulation + EKF + Nav2 sur la carte enregistrée |
| `config/ekf.yaml` | fusion odométrie des roues + IMU |
| `config/slam.yaml` | paramètres de `slam_toolbox` |
| `config/nav2_params.yaml` | paramètres de Nav2 |
| `maps/` | cartes enregistrées (`piece.yaml`, `piece.pgm`) |
| `rviz/slam.rviz` | configuration RViz chargée par `sim.launch.py` |

## Installation (une seule fois)

```bash
sudo apt install -y ros-lyrical-desktop ros-dev-tools \
  ros-lyrical-slam-toolbox ros-lyrical-nav2-bringup ros-lyrical-nav2-map-server \
  ros-lyrical-robot-localization ros-lyrical-xacro \
  ros-lyrical-ros-gz-sim ros-lyrical-ros-gz-bridge \
  ros-lyrical-robot-state-publisher ros-lyrical-joint-state-publisher-gui \
  ros-lyrical-teleop-twist-keyboard
```

## Compiler

Toujours depuis la **racine** du workspace (jamais depuis `src/`).

```bash
cd ~/Bureau/autonomous_mobile_robot
colcon build --symlink-install
source install/setup.bash
```

- Un seul paquet : `colcon build --symlink-install --packages-select robot_description`
- Repartir de zéro pour un paquet : `rm -rf build/NOM install/NOM`, puis rebuild
- Avec `--symlink-install`, une modification d'un fichier Python, YAML, xacro ou launch existant est prise en compte **sans recompiler** (il faut seulement relancer le launch). Un **nouveau** fichier ou dossier demande un rebuild.

## Lancer

Chaque commande dans un terminal où la « règle d'or » a été faite.

### 1. Voir le modèle du robot (sans simulateur)

```bash
ros2 launch robot_description display.launch.py
```

Dans RViz : **Fixed Frame** = `base_footprint`, **Add > RobotModel**, **Description Topic** = `/robot_description`.

### 2. Cartographier (simulation + EKF + SLAM)

```bash
ros2 launch robot_bringup sim.launch.py
```

Dans un autre terminal, conduire le robot au clavier (garder cette fenêtre au premier plan : `i` avance, `j`/`l` tournent, `,` recule) :

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

RViz s'ouvre avec la configuration `robot_bringup/rviz/slam.rviz` : vue de dessus dans le repère `map`, avec le modèle du robot (`/robot_description`), la carte (`/map`) et le scan (`/scan`). Pour la modifier : changer l'affichage dans RViz, puis **File → Save Config As** vers `src/robot_bringup/rviz/slam.rviz`. Avancer lentement.

Enregistrer la carte (quand elle est complète) :

```bash
ros2 run nav2_map_server map_saver_cli -f ~/Bureau/autonomous_mobile_robot/src/robot_bringup/maps/piece
```

### 3. Naviguer sur la carte (simulation + EKF + Nav2)

Ne pas lancer en même temps que le SLAM : les deux publient `map → odom`.

```bash
ros2 launch robot_bringup navigation.launch.py
```

Dans RViz : **2D Pose Estimate** pour donner la position initiale du robot, puis **Nav2 Goal** pour un objectif.

### 4. Gazebo seul (sans EKF ni SLAM)

```bash
ros2 launch robot_gazebo sim.launch.py
```

## Vérifications utiles

```bash
ros2 topic list
ros2 topic hz /scan                      # LiDAR, environ 10 Hz
ros2 topic hz /odom                      # odométrie, environ 30 Hz
ros2 topic echo /odometry/filtered --once
ros2 topic info /tf -v                   # robot_state_publisher et ekf_filter_node, pas le pont Gazebo
ros2 topic info /cmd_vel -v              # doit être geometry_msgs/msg/Twist
ros2 run tf2_ros tf2_echo odom base_footprint
ros2 run tf2_ros tf2_echo map base_footprint
```

Arbre des transformations attendu : `map → odom → base_footprint → base_link → capteurs et roues`.

## Pièges rencontrés

- **`colcon build` depuis `src/`** : crée `build/install/log` dans `src/` et provoque « Duplicate package names ». Toujours compiler depuis la racine. Nettoyer avec `rm -rf src/build src/install src/log`.
- **Nom du paquet** : le nom du dossier, `<name>` dans `package.xml`, `project()` dans `CMakeLists.txt` et les `get_package_share_directory('...')` doivent être identiques.
- **Dossier manquant** : si `colcon` dit qu'un dossier est introuvable (`maps`, `urdf`, `launch`…), il est listé dans `install(DIRECTORY ...)` du `CMakeLists.txt` sans exister. Le créer (avec un fichier `.gitkeep` pour que Git le conserve).
- **`cmd_vel` Twist ou TwistStamped** : Nav2 publie par défaut en `TwistStamped`, le pont Gazebo attend un `Twist`. Dans `nav2_params.yaml`, mettre `enable_stamped_cmd_vel: false` pour tous les nœuds concernés.
- **Deux sources pour `odom → base_footprint`** : seul l'EKF doit la publier. Pas de `<tf_topic>` dans le plugin DiffDrive du xacro, pas de bloc `tf` dans `bridge.yaml`.
- **SLAM et Nav2 ensemble** : ne jamais les lancer ensemble.
- **`display.launch.py` pendant la simulation** : il démarre un second `robot_state_publisher` et un `joint_state_publisher_gui` qui entrent en conflit avec Gazebo. L'utiliser seulement pour vérifier le modèle seul.
- **Indentation Python** (`IndentationError` dans un launch) : 4 espaces partout, pas de tabulations.
- **Environnement Python actif** : ROS s'installe et se lance hors venv. Pour PyTorch dans un nœud ROS : `source ~/venvs/ros_vision/bin/activate`, puis `python fichier.py` (pas `ros2 run`).
- **Modification non prise en compte** : relancer entièrement le launch (Ctrl+C, `pkill -f "gz sim"; pkill -f gz-sim-main`, relancer) et rouvrir RViz.
- **Serveur Gazebo resté actif** : `pkill -f "gz sim"` ne suffit pas toujours, car le serveur de simulation tourne sous le nom `gz-sim-main`. Un serveur oublié continue de publier sur les mêmes topics (`/odom`, `/scan`, `/imu`…) et fausse tout ce qui suit. Toujours ajouter `pkill -f gz-sim-main`, et vérifier avec `pgrep -af gz-sim-main` qu'il ne reste rien.
- **Robot invisible dans Gazebo, visible dans RViz** : Gazebo ne trouve pas les meshes `package://robot_description/...`. Le `package.xml` de `robot_description` doit exporter `<gazebo_ros gazebo_model_path="${prefix}/../"/>` (lu par le launch de `ros_gz_sim` pour remplir `GZ_SIM_RESOURCE_PATH`), puis rebuild.
- **Plaques en morceaux ou trouées dans Gazebo** : faces du mesh orientées à l'envers (Gazebo n'affiche que l'avant des faces) ou mesh trop simplifié. Les STL doivent être maillés sans réduction et en double face : voir « Modèle 3D » plus bas.
- **Carte tournée ou murs dédoublés en simulation** : les roues patinent dans Gazebo et l'odométrie (calculée à partir de la rotation des roues) ne le voit pas. Avec une collision de roue en cylindre, le robot ne parcourait que 0,53 m pour 2 m commandés et 1176° pour 4 tours. Solution : collision de roue en **sphère** de même rayon dans le xacro. Pour vérifier, comparer le lacet de `ros2 run tf2_ros tf2_echo odom base_footprint` à l'orientation réelle dans Gazebo après quelques tours sur place.
- **FreeCAD (snap) figé à l'ouverture d'un fichier** : c'est la fenêtre de choix de fichier qui bloque (CPU à 0 %). Importer depuis la console Python (**Affichage → Panneaux → Console Python**) : `import Part; Part.insert('/chemin/fichier.IGS', App.ActiveDocument.Name)`.
- **Pilote du LiDAR (`sllidar_ros2`) : `Unknown CMake command "ament_target_dependencies"`** : cette commande n'existe plus dans ROS 2 Lyrical, et le pilote de Slamtec (cloné dans `src/sllidar_ros2/`, exclu de Git) l'utilise encore. Dans son `CMakeLists.txt`, remplacer les deux blocs `ament_target_dependencies(sllidar_node ...)` et `ament_target_dependencies(sllidar_client ...)` par `target_link_libraries(<cible> rclcpp::rclcpp ${std_srvs_TARGETS} ${sensor_msgs_TARGETS})`. Correction locale : à refaire si le pilote est re-téléchargé. Si l'erreur est `Could not find ... ament_cmake`, c'est que `/opt/ros/lyrical/setup.bash` n'a pas été sourcé.

## Paramètres du robot (châssis Yahboom alu 2WD)

Dans `src/robot_description/urdf/robot.urdf.xacro`. Les cotes viennent du modèle CAD Yahboom (IGES).

| Paramètre | Valeur | Statut |
|---|---|---|
| Châssis (L × l × h) | 228 × 148 × 103 mm | CAD |
| Rayon des roues (`wheel_radius`) | 0,0335 m (pneu de 67 mm) | CAD |
| `wheel_width` | 0,0271 m | CAD |
| `wheel_separation` (entraxe) | 0,1203 m | CAD |
| Roues folles (`caster_x`, `caster_y`) | 0,1164 m devant l'axe, ±0,028 m | CAD, point de contact approché |
| Moteurs | type L 520, 12 V, réduction 1:40, 300 tr/min | fiche produit |
| Encodeur | Hall 11 lignes, soit 44 comptes/tour moteur en quadrature, 1 760 comptes/tour de roue | calculé |
| Masses | châssis 0,9 kg, roue 0,06 kg | **estimées, à peser** |
| Position du LiDAR et de l'IMU | dans le xacro | **provisoire** |

Repère : `base_link` au milieu de l'axe des roues motrices, x vers les roues folles (avant), y à gauche, z vers le haut.

La vitesse à vide annoncée (1,2 m/s) ne correspond pas à 300 tr/min avec une roue de 67 mm (environ 1,05 m/s) : à mesurer. En navigation, limiter à environ 0,3 m/s.

Côté électrique : courant de blocage de 4 A par moteur, donc fusible et interrupteur général sur la batterie.

## Modèle 3D (meshes)

Les STL de `src/robot_description/meshes/` (châssis, roue gauche, roue droite) sont générés depuis le fichier IGES de Yahboom par `src/robot_description/scripts/iges_vers_stl.py`, avec FreeCAD sans interface :

```bash
cd ~/Bureau/autonomous_mobile_robot
freecad.cmd src/robot_description/scripts/iges_vers_stl.py
```

Le script repère les pièces des roues motrices d'après leur position, place le modèle dans le repère `base_link` (le châssis centré sur le milieu de l'axe, chaque roue sur son propre centre), maille sans réduction (tolérance 0,1 mm) et écrit des STL en mètres, en double face. Pour tester sans écraser les meshes du paquet : `SORTIE_STL=$HOME/Bureau/cad/test freecad.cmd ...` (le dossier doit exister).

Le xacro n'utilise les meshes que pour l'affichage. Les collisions sont des formes simples (boîte, cylindres, sphères).

## Suite prévue

- [ ] Mesurer sur le kit monté la hauteur du LiDAR et la position de l'IMU, mettre à jour le xacro
- [ ] Peser le robot et mettre à jour les masses du xacro
- [ ] Trouver le protocole de la carte MSPM0 (liaison avec le Pi 5, commande des moteurs, lecture des encodeurs)
- [ ] Écrire le nœud ROS 2 du vrai robot : publie `/odom` et `/joint_states`, reçoit `/cmd_vel`
- [ ] Brancher le vrai LiDAR et l'IMU, adapter `robot_bringup` avec un argument `use_sim`
- [ ] Réinstaller le Raspberry Pi 5 en Ubuntu 26.04 avec ROS 2 Lyrical (`ros-base`)
- [ ] Régler l'EKF et Nav2 avec les vraies mesures

## Git

```bash
cd ~/Bureau/autonomous_mobile_robot
git status
git add .
git commit -m "Message"
git push
```

Le `.gitignore` doit contenir au minimum :

```
build/
install/
log/
__pycache__/
*.pyc
```