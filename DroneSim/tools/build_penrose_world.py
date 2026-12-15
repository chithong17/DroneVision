#!/usr/bin/env python3
"""Sinh file SDF thế giới 3D Sảnh Penrose - Đại học FPT chuẩn theo ảnh thật:
- Sàn gạch ngôi sao Penrose xanh-kem (texture PNG)
- 4 tầng hành lang trắng + tay vịn inox + ban công nhô ra giếng trời (làm điểm giao hàng tầng 2, 3, 4)
- Thang máy kính khung thép xanh nhạt góc Đông-Nam chạy xuyên 4 tầng
- Hộp cứu hỏa đỏ, cửa gỗ nâu-cam, cửa sổ tầng 4, cột vuông trắng, mái kính giếng trời
- 2 điểm Home (H1, H2) và 5 điểm Giao hàng đa tầng (Tầng 1, 2, 3, 4) có mã ArUco riêng!
"""

from __future__ import annotations

from pathlib import Path

OUT_PATH = Path(__file__).resolve().parent.parent / "worlds" / "fpt_penrose.sdf"


def box_model(
    name: str,
    x: float,
    y: float,
    z: float,
    sx: float,
    sy: float,
    sz: float,
    rgba: tuple[float, float, float, float],
    collide: bool = True,
) -> str:
    r, g, b, a = rgba
    col_xml = (
        f"<collision name='col'><geometry><box><size>{sx:.3f} {sy:.3f} {sz:.3f}</size></box></geometry></collision>"
        if collide
        else ""
    )
    return f"""
    <model name="{name}">
      <static>true</static>
      <pose>{x:.3f} {y:.3f} {z:.3f} 0 0 0</pose>
      <link name="link">
        {col_xml}
        <visual name="vis">
          <geometry><box><size>{sx:.3f} {sy:.3f} {sz:.3f}</size></box></geometry>
          <material>
            <ambient>{r*0.78:.3f} {g*0.78:.3f} {b*0.78:.3f} {a:.2f}</ambient>
            <diffuse>{r:.3f} {g:.3f} {b:.3f} {a:.2f}</diffuse>
          </material>
        </visual>
      </link>
    </model>"""


def build_person(name: str, x: float, y: float, shirt_rgba: tuple[float, float, float, float]) -> str:
    r, g, b, _ = shirt_rgba
    return f"""
    <model name="{name}">
      <static>true</static>
      <pose>{x:.3f} {y:.3f} 0 0 0 0</pose>
      <link name="link">
        <collision name="col">
          <pose>0 0 0.85 0 0 0</pose>
          <geometry><cylinder><radius>0.26</radius><length>1.70</length></cylinder></geometry>
        </collision>
        <visual name="legs">
          <pose>0 0 0.42 0 0 0</pose>
          <geometry><cylinder><radius>0.15</radius><length>0.84</length></cylinder></geometry>
          <material><ambient>0.12 0.14 0.22 1</ambient><diffuse>0.16 0.18 0.28 1</diffuse></material>
        </visual>
        <visual name="torso">
          <pose>0 0 1.12 0 0 0</pose>
          <geometry><cylinder><radius>0.22</radius><length>0.58</length></cylinder></geometry>
          <material><ambient>{r*0.75:.2f} {g*0.75:.2f} {b*0.75:.2f} 1</ambient><diffuse>{r:.2f} {g:.2f} {b:.2f} 1</diffuse></material>
        </visual>
        <visual name="head">
          <pose>0 0 1.56 0 0 0</pose>
          <geometry><sphere><radius>0.13</radius></sphere></geometry>
          <material><ambient>0.75 0.60 0.48 1</ambient><diffuse>0.88 0.72 0.58 1</diffuse></material>
        </visual>
      </link>
    </model>"""


def build_potted_plant(name: str, x: float, y: float) -> str:
    return f"""
    <model name="{name}">
      <static>true</static>
      <pose>{x:.3f} {y:.3f} 0 0 0 0</pose>
      <link name="link">
        <collision name="col">
          <pose>0 0 0.70 0 0 0</pose>
          <geometry><cylinder><radius>0.36</radius><length>1.40</length></cylinder></geometry>
        </collision>
        <visual name="pot">
          <pose>0 0 0.28 0 0 0</pose>
          <geometry><cylinder><radius>0.25</radius><length>0.56</length></cylinder></geometry>
          <material><ambient>0.82 0.82 0.80 1</ambient><diffuse>0.92 0.92 0.90 1</diffuse></material>
        </visual>
        <visual name="foliage">
          <pose>0 0 0.95 0 0 0</pose>
          <geometry><sphere><radius>0.40</radius></sphere></geometry>
          <material><ambient>0.12 0.42 0.16 1</ambient><diffuse>0.18 0.58 0.22 1</diffuse></material>
        </visual>
      </link>
    </model>"""


def build_pad(name: str, x: float, y: float, z: float, texture_file: str, is_home: bool) -> str:
    col = "0.15 0.38 0.82 1" if is_home else "0.14 0.68 0.28 1"
    return f"""
    <model name="{name}">
      <static>true</static>
      <pose>{x:.3f} {y:.3f} {z + 0.008:.3f} 0 0 0</pose>
      <link name="link">
        <visual name="pad_base">
          <geometry><box><size>0.80 0.80 0.015</size></box></geometry>
          <material><ambient>{col}</ambient><diffuse>{col}</diffuse></material>
        </visual>
        <visual name="aruco_surface">
          <pose>0 0 0.009 0 0 0</pose>
          <geometry><box><size>0.62 0.62 0.002</size></box></geometry>
          <material>
            <ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse>
            <pbr><metal><albedo_map>textures/{texture_file}</albedo_map></metal></pbr>
          </material>
        </visual>
      </link>
    </model>"""


def build_balcony_bay(
    name: str,
    side: str,  # "east" (+X) hoặc "west" (-X)
    y_center: float,
    z_floor: float,
    atrium_half_w: float,
) -> str:
    """Xây ban công trắng nhô ra vào lòng giếng trời (kiến trúc đặc trưng Penrose) làm bãi đáp tầng cao."""
    bay_w = 2.0   # Nhô vào giếng trời 2.0m
    bay_l = 2.4   # Chiều dài dọc sảnh 2.4m
    cx = (atrium_half_w - bay_w / 2.0) if side == "east" else -(atrium_half_w - bay_w / 2.0)
    WHITE = (0.96, 0.96, 0.95, 1.0)
    FLOOR_CREAM = (0.88, 0.86, 0.80, 1.0)
    SILVER = (0.78, 0.80, 0.82, 1.0)

    xml = []
    # Sàn ban công (có collision để drone đáp xuống đứng thật trên ban công!)
    xml.append(box_model(f"{name}_slab", cx, y_center, z_floor - 0.09, bay_w, bay_l, 0.18, FLOOR_CREAM, collide=True))
    # Lan can thấp 0.35m ở 2 mép bên (mặt quay vào giếng trời để thấp 0.15m cho drone bay vào dễ dàng)
    xml.append(box_model(f"{name}_lip_n", cx, y_center + bay_l / 2.0, z_floor + 0.18, bay_w, 0.10, 0.36, WHITE, collide=True))
    xml.append(box_model(f"{name}_lip_s", cx, y_center - bay_l / 2.0, z_floor + 0.18, bay_w, 0.10, 0.36, WHITE, collide=True))
    front_x = (atrium_half_w - bay_w) if side == "east" else -(atrium_half_w - bay_w)
    xml.append(box_model(f"{name}_lip_front", front_x, y_center, z_floor + 0.08, 0.10, bay_l, 0.16, SILVER, collide=False))
    return "\n".join(xml)


def build_glass_elevator(atrium_half_w: float, total_h: float) -> str:
    """Thang máy kính khung thép xanh nhạt ở góc Đông-Nam giếng trời (giống bên phải ảnh thật)."""
    ex = atrium_half_w - 0.95
    ey = -6.4
    ew, el = 1.9, 2.0
    GLASS = (0.74, 0.90, 0.88, 0.32)
    STEEL_MINT = (0.72, 0.80, 0.72, 1.0)
    parts = [
        # 4 trụ thép góc chạy xuyên 4 tầng
        box_model("elev_post_1", ex - ew / 2, ey - el / 2, total_h / 2, 0.14, 0.14, total_h, STEEL_MINT),
        box_model("elev_post_2", ex + ew / 2, ey - el / 2, total_h / 2, 0.14, 0.14, total_h, STEEL_MINT),
        box_model("elev_post_3", ex - ew / 2, ey + el / 2, total_h / 2, 0.14, 0.14, total_h, STEEL_MINT),
        box_model("elev_post_4", ex + ew / 2, ey + el / 2, total_h / 2, 0.14, 0.14, total_h, STEEL_MINT),
        # Vách kính mờ
        box_model("elev_glass_w", ex - ew / 2, ey, total_h / 2, 0.04, el, total_h, GLASS, collide=True),
        box_model("elev_glass_n", ex, ey + el / 2, total_h / 2, ew, 0.04, total_h, GLASS, collide=True),
        # Cabin thang máy đang dừng ở tầng 2
        box_model("elev_cabin", ex, ey, 4.6, ew - 0.25, el - 0.25, 2.2, (0.85, 0.88, 0.86, 0.55), collide=False),
    ]
    # Thanh giằng ngang mỗi tầng
    for fl in range(1, 5):
        zf = fl * 3.4 - 0.2
        parts.append(box_model(f"elev_beam_w_{fl}", ex - ew / 2, ey, zf, 0.12, el, 0.14, STEEL_MINT, collide=False))
        parts.append(box_model(f"elev_beam_n_{fl}", ex, ey + el / 2, zf, ew, 0.12, 0.14, STEEL_MINT, collide=False))
    return "\n".join(parts)


def build_world() -> str:
    parts: list[str] = []

    atrium_w = 12.2   # Giếng trời rộng X: -6.1 .. +6.1
    atrium_l = 17.6   # Giếng trời dài Y: -8.8 .. +8.8
    half_w = atrium_w / 2.0
    half_l = atrium_l / 2.0
    corridor_w = 3.0
    outer_w = atrium_w + 2 * corridor_w
    outer_l = atrium_l + 2 * corridor_w
    floor_h = 3.4
    num_floors = 4
    total_h = floor_h * num_floors  # 13.6m

    WHITE = (0.96, 0.96, 0.95, 1.0)
    CORRIDOR_CREAM = (0.90, 0.89, 0.84, 1.0)
    RAIL_SILVER = (0.80, 0.82, 0.84, 1.0)
    DOOR_ORANGE_WOOD = (0.68, 0.38, 0.16, 1.0)
    FIRE_RED = (0.82, 0.12, 0.12, 1.0)
    FPT_ORANGE = (0.95, 0.43, 0.12, 1.0)
    TABLE_WOOD = (0.62, 0.46, 0.30, 1.0)
    GLASS_SKY = (0.82, 0.92, 0.96, 0.30)
    WINDOW_GLASS = (0.70, 0.82, 0.86, 0.65)
    STEEL_WHITE = (0.88, 0.89, 0.90, 1.0)

    # 1. Sàn tầng 1 lát texture gạch ngôi sao xanh-kem Penrose
    parts.append(f"""
    <model name="penrose_star_floor">
      <static>true</static>
      <pose>0 0 -0.05 0 0 0</pose>
      <link name="link">
        <collision name="col">
          <geometry><box><size>{outer_w + 2:.2f} {outer_l + 2:.2f} 0.10</size></box></geometry>
        </collision>
        <visual name="corridor_base">
          <geometry><box><size>{outer_w + 2:.2f} {outer_l + 2:.2f} 0.10</size></box></geometry>
          <material><ambient>0.85 0.84 0.80 1</ambient><diffuse>0.92 0.91 0.86 1</diffuse></material>
        </visual>
        <visual name="penrose_tiles">
          <pose>0 0 0.052 0 0 0</pose>
          <geometry><box><size>{atrium_w:.2f} {atrium_l:.2f} 0.004</size></box></geometry>
          <material>
            <ambient>0.9 0.9 0.9 1</ambient><diffuse>1 1 1 1</diffuse>
            <pbr><metal><albedo_map>textures/penrose_floor.png</albedo_map></metal></pbr>
          </material>
        </visual>
      </link>
    </model>""")

    # 2. 4 bức tường bao ngoài của tòa nhà
    parts.append(box_model("outer_wall_west", -outer_w / 2, 0, total_h / 2, 0.25, outer_l, total_h, WHITE))
    parts.append(box_model("outer_wall_east", outer_w / 2, 0, total_h / 2, 0.25, outer_l, total_h, WHITE))
    parts.append(box_model("outer_wall_north", 0, outer_l / 2, total_h / 2, outer_w, 0.25, total_h, WHITE))
    parts.append(box_model("outer_wall_south", 0, -outer_l / 2, total_h / 2, outer_w, 0.25, total_h, WHITE))

    # 3. Cột vuông trắng lớn chạy xuyên 4 tầng ở mặt Bắc & Nam
    parts.append(box_model("penrose_pillar_n", 0, half_l - 0.15, total_h / 2, 0.72, 0.72, total_h, WHITE))
    parts.append(box_model("penrose_pillar_s", -2.8, -half_l + 0.15, total_h / 2, 0.72, 0.72, total_h, WHITE))

    # 4. Hành lang 3 tầng trên (Tầng 2 z=3.4, Tầng 3 z=6.8, Tầng 4 z=10.2) + lan can trắng + tay vịn inox
    for fl in range(1, num_floors):
        zf = fl * floor_h
        parts.append(box_model(f"corridor_w_f{fl}", -(atrium_w + corridor_w) / 2, 0, zf - 0.09, corridor_w, outer_l, 0.18, CORRIDOR_CREAM))
        parts.append(box_model(f"corridor_e_f{fl}", (atrium_w + corridor_w) / 2, 0, zf - 0.09, corridor_w, outer_l, 0.18, CORRIDOR_CREAM))
        parts.append(box_model(f"corridor_n_f{fl}", 0, (atrium_l + corridor_w) / 2, zf - 0.09, atrium_w, corridor_w, 0.18, CORRIDOR_CREAM))
        parts.append(box_model(f"corridor_s_f{fl}", 0, -(atrium_l + corridor_w) / 2, zf - 0.09, atrium_w, corridor_w, 0.18, CORRIDOR_CREAM))

        parapet_z = zf + 0.50
        rail_z = zf + 1.06
        parts.append(box_model(f"parapet_w_f{fl}", -half_w, 0, parapet_z, 0.14, atrium_l, 0.96, WHITE))
        parts.append(box_model(f"parapet_e_f{fl}", half_w, 0, parapet_z, 0.14, atrium_l, 0.96, WHITE))
        parts.append(box_model(f"parapet_n_f{fl}", 0, half_l, parapet_z, atrium_w, 0.14, 0.96, WHITE))
        parts.append(box_model(f"parapet_s_f{fl}", 0, -half_l, parapet_z, atrium_w, 0.14, 0.96, WHITE))

        parts.append(box_model(f"rail_w_f{fl}", -half_w, 0, rail_z, 0.08, atrium_l, 0.06, RAIL_SILVER, collide=False))
        parts.append(box_model(f"rail_e_f{fl}", half_w, 0, rail_z, 0.08, atrium_l, 0.06, RAIL_SILVER, collide=False))
        parts.append(box_model(f"rail_n_f{fl}", 0, half_l, rail_z, atrium_w, 0.08, 0.06, RAIL_SILVER, collide=False))
        parts.append(box_model(f"rail_s_f{fl}", 0, -half_l, rail_z, atrium_w, 0.08, 0.06, RAIL_SILVER, collide=False))

    # 5. Ban công nhô ra vào giếng trời (làm bãi đáp giao hàng Tầng 2, 3, 4 — đặt so le nhau cho thoáng phía trên!)
    parts.append(build_balcony_bay("balcony_f2_east", "east", +1.5, 3.4, half_w))
    parts.append(build_balcony_bay("balcony_f2_west", "west", -1.0, 3.4, half_w))
    parts.append(build_balcony_bay("balcony_f3_east", "east", -2.5, 6.8, half_w))
    parts.append(build_balcony_bay("balcony_f4_west", "west", +2.0, 10.2, half_w))

    # 6. Thang máy kính khung thép xanh nhạt góc Đông-Nam
    parts.append(build_glass_elevator(half_w, total_h))

    # 7. Cửa gỗ cam-nâu + hộp cứu hỏa đỏ + dãy cửa sổ tầng 4 giống ảnh thật
    for fl in range(0, 3):
        zd = fl * floor_h + 1.15
        for idx, dy in enumerate((-5.5, -1.5, 2.5, 6.0)):
            parts.append(box_model(f"door_w_f{fl}_{idx}", -outer_w / 2 + 0.16, dy, zd, 0.08, 1.15, 2.2, DOOR_ORANGE_WOOD, collide=False))
            parts.append(box_model(f"door_e_f{fl}_{idx}", outer_w / 2 - 0.16, dy, zd, 0.08, 1.15, 2.2, DOOR_ORANGE_WOOD, collide=False))
        # Hộp cứu hỏa đỏ nổi bật ở hành lang phía Bắc mỗi tầng
        parts.append(box_model(f"firebox_n_f{fl}", -1.8, outer_l / 2 - 0.22, fl * floor_h + 1.25, 0.50, 0.22, 0.72, FIRE_RED, collide=False))
        parts.append(box_model(f"firebox_n2_f{fl}", 2.2, outer_l / 2 - 0.22, fl * floor_h + 1.25, 0.50, 0.22, 0.72, FIRE_RED, collide=False))

    # Dãy cửa sổ kính dọc hành lang tầng 4 phía Đông (rất đặc trưng trong ảnh mới!)
    for idx, wy in enumerate((-5.0, -3.6, -2.2, -0.8, 0.6, 2.0, 3.4, 4.8)):
        parts.append(box_model(f"win_f4_e_{idx}", half_w + 0.12, wy, 10.2 + 1.85, 0.08, 0.75, 1.35, WINDOW_GLASS, collide=False))

    # 8. Mái kính giếng trời khung lưới trắng sáng phía trên cùng (z = 13.6m)
    parts.append(box_model("skylight_glass", 0, 0, total_h + 0.15, atrium_w + 0.4, atrium_l + 0.4, 0.05, GLASS_SKY, collide=False))
    for bx in range(-6, 7, 2):
        parts.append(box_model(f"roof_beam_x_{bx+10}", bx, 0, total_h, 0.12, atrium_l, 0.18, STEEL_WHITE, collide=False))
    for by in range(-8, 9, 2):
        parts.append(box_model(f"roof_beam_y_{by+10}", 0, by, total_h, atrium_w, 0.12, 0.18, STEEL_WHITE, collide=False))

    # 9. Vật cản thực tế dưới sảnh tầng 1 (để test VFH+ FPV né vật cản)
    parts.append(box_model("fpt_standee_1", -0.2, -2.0, 1.05, 0.85, 0.18, 2.10, FPT_ORANGE))
    parts.append(box_model("fpt_standee_2", 1.8, 1.9, 1.05, 0.85, 0.18, 2.10, FPT_ORANGE))
    parts.append(box_model("event_table_center", 0.9, -0.1, 0.42, 1.75, 0.82, 0.84, TABLE_WOOD))
    parts.append(box_model("event_table_cloth", 0.9, -0.1, 0.86, 1.80, 0.86, 0.04, FPT_ORANGE, collide=False))
    parts.append(build_potted_plant("plant_1", -1.9, 0.6))
    parts.append(build_potted_plant("plant_2", -0.4, 2.8))
    parts.append(build_potted_plant("plant_3", 3.3, -3.2))
    parts.append(build_potted_plant("plant_4", -3.4, 4.0))
    parts.append(build_person("student_1", 0.5, 2.1, (0.95, 0.43, 0.12, 1.0)))
    parts.append(build_person("student_2", -2.2, -2.8, (0.18, 0.38, 0.80, 1.0)))

    # 10. Các bãi đáp ArUco (2 Home tầng 1 + 5 điểm giao hàng từ Tầng 1 đến Tầng 4!)
    parts.append(build_pad("pad_home_h1", 0.0, -5.5, 0.0, "aruco_id1_home.png", is_home=True))
    parts.append(build_pad("pad_home_h2", 3.0, -5.0, 0.0, "aruco_id2_home2.png", is_home=True))
    parts.append(build_pad("pad_f1_north", 0.0, +5.5, 0.0, "aruco_id0_delivery.png", is_home=False))
    parts.append(build_pad("pad_f2_east", +5.1, +1.5, 3.4, "aruco_id3_f2_east.png", is_home=False))
    parts.append(build_pad("pad_f2_west", -5.1, -1.0, 3.4, "aruco_id4_f2_west.png", is_home=False))
    parts.append(build_pad("pad_f3_east", +5.1, -2.5, 6.8, "aruco_id5_f3_east.png", is_home=False))
    parts.append(build_pad("pad_f4_west", -5.1, +2.0, 10.2, "aruco_id6_f4_west.png", is_home=False))

    # 11. Drone FPV giao hàng xuất phát tại Home H1 (0.0, -5.5, 1.15)
    parts.append("""
    <model name="delivery_drone">
      <pose>0 -5.5 1.15 0 0 1.5708</pose>
      <link name="base_link">
        <gravity>false</gravity>
        <inertial>
          <mass>1.2</mass>
          <inertia><ixx>8.0</ixx><iyy>8.0</iyy><izz>0.04</izz></inertia>
        </inertial>
        <collision name="body_col">
          <geometry><cylinder><radius>0.22</radius><length>0.10</length></cylinder></geometry>
        </collision>
        <visual name="body_vis">
          <geometry><box><size>0.22 0.22 0.08</size></box></geometry>
          <material><ambient>0.12 0.14 0.18 1</ambient><diffuse>0.18 0.22 0.28 1</diffuse></material>
        </visual>
        <visual name="arm_1">
          <pose>0 0 0 0 0 0.7854</pose>
          <geometry><box><size>0.55 0.03 0.02</size></box></geometry>
          <material><ambient>0.25 0.25 0.25 1</ambient><diffuse>0.35 0.35 0.35 1</diffuse></material>
        </visual>
        <visual name="arm_2">
          <pose>0 0 0 0 0 -0.7854</pose>
          <geometry><box><size>0.55 0.03 0.02</size></box></geometry>
          <material><ambient>0.25 0.25 0.25 1</ambient><diffuse>0.35 0.35 0.35 1</diffuse></material>
        </visual>
        <visual name="rotor_fl">
          <pose>0.19 0.19 0.03 0 0 0</pose>
          <geometry><cylinder><radius>0.11</radius><length>0.008</length></cylinder></geometry>
          <material><ambient>0.9 0.15 0.15 0.85</ambient><diffuse>0.95 0.2 0.2 0.85</diffuse></material>
        </visual>
        <visual name="rotor_fr">
          <pose>0.19 -0.19 0.03 0 0 0</pose>
          <geometry><cylinder><radius>0.11</radius><length>0.008</length></cylinder></geometry>
          <material><ambient>0.9 0.15 0.15 0.85</ambient><diffuse>0.95 0.2 0.2 0.85</diffuse></material>
        </visual>
        <visual name="rotor_rl">
          <pose>-0.19 0.19 0.03 0 0 0</pose>
          <geometry><cylinder><radius>0.11</radius><length>0.008</length></cylinder></geometry>
          <material><ambient>0.15 0.45 0.95 0.85</ambient><diffuse>0.2 0.55 1.0 0.85</diffuse></material>
        </visual>
        <visual name="rotor_rr">
          <pose>-0.19 -0.19 0.03 0 0 0</pose>
          <geometry><cylinder><radius>0.11</radius><length>0.008</length></cylinder></geometry>
          <material><ambient>0.15 0.45 0.95 0.85</ambient><diffuse>0.2 0.55 1.0 0.85</diffuse></material>
        </visual>
        <sensor name="fpv_camera" type="camera">
          <pose>0.14 0 0.02 0 0.22 0</pose>
          <always_on>true</always_on>
          <update_rate>20</update_rate>
          <visualize>true</visualize>
          <topic>/drone/fpv_camera</topic>
          <camera>
            <horizontal_fov>1.45</horizontal_fov>
            <image><width>640</width><height>480</height><format>R8G8B8</format></image>
            <clip><near>0.05</near><far>35.0</far></clip>
          </camera>
        </sensor>
        <sensor name="downward_camera" type="camera">
          <pose>0 0 -0.06 0 1.5708 0</pose>
          <always_on>true</always_on>
          <update_rate>20</update_rate>
          <visualize>false</visualize>
          <topic>/drone/camera</topic>
          <camera>
            <horizontal_fov>1.047</horizontal_fov>
            <image><width>640</width><height>480</height><format>R8G8B8</format></image>
            <clip><near>0.05</near><far>35.0</far></clip>
          </camera>
        </sensor>
      </link>
      <plugin filename="gz-sim-velocity-control-system" name="gz::sim::systems::VelocityControl">
        <topic>/model/delivery_drone/cmd_vel</topic>
      </plugin>
      <plugin filename="gz-sim-odometry-publisher-system" name="gz::sim::systems::OdometryPublisher">
        <odom_topic>/model/delivery_drone/odometry</odom_topic>
        <odom_publish_frequency>25</odom_publish_frequency>
        <dimensions>3</dimensions>
      </plugin>
    </model>""")

    body = "\n".join(parts)
    return f"""<?xml version="1.0" ?>
<sdf version="1.9">
  <world name="fpt_penrose">
    <physics name="1ms" type="ignored">
      <max_step_size>0.004</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>

    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors">
      <render_engine>ogre2</render_engine>
    </plugin>

    <scene>
      <ambient>0.72 0.72 0.70 1</ambient>
      <background>0.88 0.92 0.96 1</background>
      <shadows>true</shadows>
    </scene>

    <light type="directional" name="skylight_sun">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 18 0 0 0</pose>
      <diffuse>0.95 0.95 0.92 1</diffuse>
      <specular>0.25 0.25 0.25 1</specular>
      <direction>-0.18 0.12 -0.97</direction>
    </light>

    <light type="point" name="atrium_fill_1">
      <pose>0 -4 11.5 0 0 0</pose>
      <diffuse>0.55 0.55 0.52 1</diffuse>
      <attenuation><range>28</range><constant>0.4</constant><linear>0.02</linear><quadratic>0.002</quadratic></attenuation>
    </light>
    <light type="point" name="atrium_fill_2">
      <pose>0 4 11.5 0 0 0</pose>
      <diffuse>0.55 0.55 0.52 1</diffuse>
      <attenuation><range>28</range><constant>0.4</constant><linear>0.02</linear><quadratic>0.002</quadratic></attenuation>
    </light>

    <!-- Góc nhìn camera GUI nhìn chéo từ hành lang tầng 3 xuống toàn sảnh + thang máy kính giống ảnh thật -->
    <gui fullscreen="0">
      <plugin filename="MinimalScene" name="3D View">
        <gz-gui>
          <title>3D View</title>
          <property type="bool" key="showTitleBar">false</property>
          <property type="string" key="state">docked</property>
        </gz-gui>
        <engine>ogre2</engine>
        <scene>scene</scene>
        <ambient_light>0.65 0.65 0.65</ambient_light>
        <background_color>0.88 0.92 0.96</background_color>
        <camera_pose>-5.2 -9.5 9.2 0 0.48 1.05</camera_pose>
      </plugin>
      <plugin filename="EntityContextMenuPlugin" name="Entity context menu"/>
      <plugin filename="GzSceneManager" name="Scene Manager"/>
      <plugin filename="InteractiveViewControl" name="Interactive view control"/>
      <plugin filename="CameraTracking" name="Camera Tracking"/>
      <plugin filename="WorldControl" name="World control">
        <gz-gui>
          <title>World control</title>
          <property type="bool" key="showTitleBar">false</property>
          <property type="bool" key="resizable">false</property>
          <property type="double" key="height">72</property>
          <property type="double" key="z">1</property>
          <property type="string" key="state">floating</property>
          <anchors target="3D View">
            <line own="left" target="left"/>
            <line own="bottom" target="bottom"/>
          </anchors>
        </gz-gui>
        <play_pause>true</play_pause>
        <step>true</step>
        <start_paused>false</start_paused>
      </plugin>
      <plugin filename="WorldStats" name="World stats">
        <gz-gui>
          <title>World stats</title>
          <property type="bool" key="showTitleBar">false</property>
          <property type="bool" key="resizable">false</property>
          <property type="double" key="height">110</property>
          <property type="double" key="width">290</property>
          <property type="double" key="z">1</property>
          <property type="string" key="state">floating</property>
          <anchors target="3D View">
            <line own="right" target="right"/>
            <line own="bottom" target="bottom"/>
          </anchors>
        </gz-gui>
        <sim_time>true</sim_time>
        <real_time>true</real_time>
        <real_time_factor>true</real_time_factor>
      </plugin>
      <plugin filename="EntityTree" name="Entity tree"/>
    </gui>
{body}
  </world>
</sdf>
"""


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(build_world(), encoding="utf-8")
    print(f"Đã tạo map Sảnh Penrose ĐH FPT 4 tầng + thang máy kính + 7 bãi đáp tại: {OUT_PATH}")


if __name__ == "__main__":
    main()
