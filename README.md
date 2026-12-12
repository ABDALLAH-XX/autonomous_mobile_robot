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
│   ├── robot_description/   modèle du robot (urdf/xacro), launch d'affichage
│   ├── robot_gazebo/        monde Gazebo, pont ROS/Gazebo, lancement de la simulation
│   ├── robot_bringup/       lancements et configs : EKF, SLAM, Nav2, cartes
│   └── mon_paquet/          premiers essais (talker/listener, caméra, détection)
├── build/  install/  log/   générés par colcon (ignorés par Git)
└── README.md
```

Dans `robot_bringup/` :

| Dossier | Contenu |
|---|---|
| `launch/sim.launch.py` | simulation + EKF + SLAM + RViz (cartographie) |
| `launch/navigation.launch.py` | simulation + EKF + Nav2 sur la carte enregistrée |
| `config/ekf.yaml` | fusion odométrie des roues + IMU |
| `config/slam.yaml` | paramètres de `slam_toolbox` |
| `config/nav2_params.yaml` | paramètres de Nav2 |
| `maps/` | cartes enregistrées (`piece.yaml`, `piece.pgm`) |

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

Dans RViz : **Fixed Frame** = `map`, ajouter **Map** (`/map`) et **LaserScan** (`/scan`). Avancer lentement.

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
- **Modification non prise en compte** : relancer entièrement le launch (Ctrl+C, `pkill -f "gz sim"`, relancer) et rouvrir RViz.

## Paramètres du robot (kit châssis 2 roues)

À mettre à jour dans `src/robot_description/urdf/mon_robot.urdf.xacro` (le nom exact du fichier est celui que charge `display.launch.py`).

| Paramètre | Valeur | Statut |
|---|---|---|
| Châssis (L × l × h) | 228 × 148 × 102 mm | fiche produit |
| Rayon des roues | 0,0325 m (pneu de 65 mm) | fiche produit |
| Moteurs | type L 520, 12 V, réduction 1:40, 300 tr/min | fiche produit |
| Encodeur | Hall 11 lignes, soit 44 comptes/tour moteur en quadrature, 1 760 comptes/tour de roue | calculé |
| `wheel_separation` (entraxe) | 0,175 m | **estimé, à mesurer sur le kit monté** |
| `wheel_width` | 0,027 m | **estimé, à mesurer** |
| Roues folles (position, rayon) | `caster_x`, `caster_y`, `caster_radius` | **estimés, à mesurer** |
| Position du LiDAR et de l'IMU | dans le xacro | **provisoire** |

La vitesse à vide annoncée (1,2 m/s) ne correspond pas à 300 tr/min avec une roue de 65 mm (environ 1,0 m/s) : à mesurer. En navigation, limiter à environ 0,3 m/s.

Côté électrique : courant de blocage de 4 A par moteur, donc fusible et interrupteur général sur la batterie.

## Suite prévue

- [ ] Mesurer l'entraxe et les positions des roues folles sur le kit monté, mettre à jour le xacro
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