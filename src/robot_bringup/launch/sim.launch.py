import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    gazebo_pkg = get_package_share_directory('robot_gazebo')
    bringup = get_package_share_directory('robot_bringup')

    sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(gazebo_pkg, 'launch', 'sim.launch.py')))

    ekf = Node(package='robot_localization', executable='ekf_node',
               name='ekf_filter_node', output='screen',
               parameters=[os.path.join(bringup, 'config', 'ekf.yaml')])

    # Affiche directement le modèle du robot, la carte et le scan (voir rviz/slam.rviz)
    rviz = Node(package='rviz2', executable='rviz2',
                arguments=['-d', os.path.join(bringup, 'rviz', 'slam.rviz')],
                parameters=[{'use_sim_time': True}])

    slam = IncludeLaunchDescription(
    PythonLaunchDescriptionSource(os.path.join(
        get_package_share_directory('slam_toolbox'), 'launch', 'online_async_launch.py')),
    launch_arguments={
        'slam_params_file': os.path.join(bringup, 'config', 'slam.yaml'),
        'use_sim_time': 'true',
    }.items())

    return LaunchDescription([sim, ekf, slam, rviz])