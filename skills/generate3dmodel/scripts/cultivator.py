"""Original wandering sword immortals. Geometry is authored in mm and exported in meters."""
from collections import defaultdict
from math import cos, pi, sin

import bpy
from mathutils import Color, Vector


def _armature(name):
    data = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    data.display_type = 'STICK'
    bpy.ops.object.mode_set(mode='EDIT')

    def bone(label, x, y, z, end, parent=None):
        joint = data.edit_bones.new(label)
        joint.head = Vector((x, y, z)) * .001
        joint.tail = Vector((x, y, end)) * .001
        joint.parent = parent
        return joint

    root = bone("Root", 0, 0, 0, 200)
    hip = bone("Pelvis", 0, 0, 960, 1140, root)
    torso = bone("Chest", 0, 0, 1140, 1590, hip)
    head = bone("Head", 0, 0, 1590, 1870, torso)
    hair = bone("Hair", 0, 120, 1800, 1320, head)
    bone("HairTip", 0, 260, 1320, 900, hair)
    for side, sign in ((".R", -1), (".L", 1)):
        x = 265 * sign
        arm = bone("UpperArm" + side, x, 0, 1490, 1170, torso)
        elbow = bone("Forearm" + side, x, 0, 1170, 900, arm)
        hand = bone("Hand" + side, x, 0, 900, 770, elbow)
        if side == ".R":
            bone("Sword", x, 0, 832, 720, hand)
        x = 108 * sign
        thigh = bone("Thigh" + side, x, 0, 960, 540, hip)
        knee = bone("Shin" + side, x, 0, 540, 120, thigh)
        bone("Foot" + side, x, 0, 120, 35, knee)
        robe = bone("Robe" + side, 105 * sign, 90, 1080, 630, hip)
        bone("RobeTip" + side, 180 * sign, 170, 630, 180, robe)
    bpy.ops.object.mode_set(mode='OBJECT')
    return rig


def _paint(name, hex_color, metal=0.0, roughness=.48, glow=0):
    rgb = Color([c / 255 for c in bytes.fromhex(hex_color)]).from_srgb_to_scene_linear()
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1.0)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF").inputs
    shader["Base Color"].default_value = mat.diffuse_color
    shader["Roughness"].default_value = roughness
    shader["Metallic"].default_value = metal
    if glow:
        (shader.get("Emission Color") or shader["Emission"]).default_value = mat.diffuse_color
        shader["Emission Strength"].default_value = glow
    return mat


def _palette(ember):
    def tone(jade, red):
        return red if ember else jade

    return {
        "cloth": _paint("Cloud silk", tone("E7F6F2", "291C34")),
        "deep": _paint("Silk lining", tone("1F5967", "73132B")),
        "trim": _paint("Brocade", tone("1FAFA6", "DC3540"), .19),
        "ink": _paint("Ink leather", "101829", .13),
        "gold": _paint("Gilt edges", tone("EEBF61", "F98E4B"), .74, .25),
        "light": _paint("Filigree", tone("FFE2A0", "FFBB67"), .57, .3),
        "skin": _paint("Porcelain", tone("F9C49C", "E6AB91"), 0, .65),
        "lip": _paint("Vermilion", "984449"),
        "hair": _paint("Hair", tone("131C34", "E3E0EF"), .12, .37),
        "lock": _paint("Hair highlights", tone("273454", "BDB5DA"), .12, .37),
        "eye": _paint("Ivory", "FFF5E1"),
        "steel": _paint("Blade", tone("D7FFFF", "463349"), .74, .17),
        "aura": _paint("Spirit stone", tone("38FBD6", "FF4D2F"), .17, .2, 2.6),
    }


class _Builder:
    def __init__(self):
        self.vertices, self.faces, self.material, self.shading = [], [], [], []
        self.batches = defaultdict(list)

    def shell(self, bone, paint, rings, smooth=True):
        """Stitch counterclockwise cross sections, capping each end."""
        n, m = len(rings[0]), len(rings)
        start = len(self.vertices)
        for ring in rings:
            for point in ring:
                influences = bone(*point) if callable(bone) else [(bone, 1)]
                for name, weight in influences:
                    if weight > 0:
                        self.batches[name, weight].append(len(self.vertices))
                self.vertices.append(tuple(v * .001 for v in point))
        for i in range(start, start + n * (m - 1), n):
            self.faces.extend([(i+j, i+(j+1)%n, i+n+(j+1)%n, i+n+j) for j in range(n)])
        self.faces.append(tuple(range(start+n-1, start-1, -1)))
        self.faces.append(tuple(range(start+(m-1)*n, start+m*n)))
        self.material.extend([paint] * ((m-1)*n + 2))
        self.shading.extend([smooth] * ((m-1)*n) + [False, False])

    def loft(self, bone, paint, rows, n=20, pleat=0, smooth=True):
        """Cross sections (height, x, y, width radius, depth radius)."""
        rings = []
        for z, x, y, rx, ry in sorted(rows):
            ring = []
            for j in range(n):
                a = 2*pi*j/n
                r = 1 + pleat * sin(7*a+z*.003)
                ring.append((x + r*rx*sin(a), y - r*ry*cos(a), z))
            rings.append(ring)
        self.shell(bone, paint, rings, smooth)

    def oval(self, bone, paint, center, size, n=12):
        x, y, z = center
        a, b, c = size
        self.loft(bone, paint, [(z + c*sin(t), x, y, a*cos(t), b*cos(t))
                                  for t in (-1.49, -1.08, -.63, -.24, .24, .63, 1.08, 1.49)], n)

    def stroke(self, bone, paint, path, n=8, flat=1, smooth=True):
        """Sweep a tapered oval along the path, preserving the broad face."""
        points = [Vector(p[:3]) for p in path]
        guide = Vector((0, 1, 0))
        rings = []
        for j, center in enumerate(points):
            tangent = (points[min(j+1, len(path)-1)] - points[max(0, j-1)]).normalized()
            across = guide.cross(tangent)
            if across.length < .001:
                across = Vector((1, 0, 0)).cross(tangent)
            across.normalize()
            guide = tangent.cross(across)
            radius = path[j][3]
            rings.append([center + radius * (cos(i*2*pi/n)*across + flat*sin(i*2*pi/n)*guide)
                          for i in range(n)])
        self.shell(bone, paint, rings, smooth)

    def finish(self, rig, paints):
        mesh = bpy.data.meshes.new(rig.name + " robes")
        mesh.from_pydata(self.vertices, [], self.faces)
        for paint in paints.values():
            mesh.materials.append(paint)
        slots = {k: i for i, k in enumerate(paints)}
        mesh.polygons.foreach_set("material_index", [slots[k] for k in self.material])
        mesh.polygons.foreach_set("use_smooth", self.shading)
        mesh.update()
        obj = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.collection.objects.link(obj)
        groups = {b.name: obj.vertex_groups.new(name=b.name) for b in rig.data.bones}
        for (name, w), ids in self.batches.items():
            groups[name].add(ids, w, 'REPLACE')
        obj.modifiers.new("Sword forms", 'ARMATURE').object = rig
        bpy.context.view_layer.update()
        return obj


def _joint(upper, lower, z, blend=45):
    def weights(x, y, h):
        t = max(0, min(1, (h - z) / (blend * 2) + .5))
        w = round(64 * t*t*(3 - 2*t)) / 64
        return [(upper, w), (lower, 1-w)]
    return weights


def _tunic(m, ember):
    b = _joint("Chest", "Pelvis", 1140, 65)
    m.loft(b, "cloth", [(925,0,0,192,122),(975,0,0,185,114),(1070,0,0,151,98),
                        (1115,0,0,144,96),(1180,0,0,153,100),(1260,0,0,172,108),
                        (1375,0,0,207,137),(1440,0,0,224,133),(1490,0,0,226,109),
                        (1522,0,0,160,84),(1544,0,0,75,65)], n=32, pleat=.025)
    m.loft("Chest", "skin", [(1515,0,0,65,65),(1570,0,1,53,52),(1670,0,0,58,61)])
    m.loft("Chest", "ink", [(1533,0,0,92,77),(1578,0,0,68,62),(1582,0,0,63,61)])
    m.loft("Chest", "gold", [(1568,0,0,76,68),(1574,0,0,72,66)])
    m.loft("Chest", "deep", [(1350,0,-125,42,14),(1480,0,-104,86,24),(1525,0,-73,82,23),
                             (1555,0,-54,65,18)])
    for s in (-1, 1):
        # Wrap the left lapel diagonally over the other at the sternum.
        lapel = [(s*67,32,1568,24), (s*83,-33,1533,27), (s*84,-94,1496,27),
                 (s*56,-132,1435,27),(0,-149,1355,25)]
        if s == 1:
            lapel.extend([(-64,-116,1260,22),(-126,-68,1168,18)])
        m.stroke(b, "deep", lapel, flat=.43)
        m.stroke(b, "gold", [(x-s*12,y-10,z,4) for x,y,z,r in lapel], flat=.7)
        m.stroke(b, "trim", [(x+s*10,y-8,z,7) for x,y,z,r in lapel], flat=.7)
        m.stroke(b, "gold", [(s*95,-107,1435,3), (s*144,-99,1455,5),
                              (s*186,-71,1490,2)], flat=.72)
        m.stroke(b, "deep", [(s*199,-47,1433,16),(s*157,-70,1290,14),
                              (s*130,-67,1150,8)], flat=.5)
    # Sash and layered belt buckle.
    hip = "Pelvis"
    m.loft(hip, "deep", [(985,0,0,184,123),(1065,0,0,168,112),(1125,0,0,164,111)])
    m.loft(hip, "ink", [(1016,0,0,181,126),(1086,0,0,174,122)])
    for h, a, d in ((1018,182,127),(1080,176,123),(1116,166,114)):
        m.loft(hip, "gold", [(h-4,0,0,a,d),(h+4,0,0,a,d)])
    for i in range(12):
        t = 2*pi*i/12
        m.oval(hip, "light", (178*sin(t), -124*cos(t), 1050), (8,8,9), 8)
    m.stroke(hip, "gold", [(0,-130,998,2),(0,-131,1050,65),(0,-130,1102,2)], n=4, flat=.32, smooth=False)
    m.stroke(hip, "aura", [(0,-153,1024,1),(0,-154,1050,20),(0,-153,1076,1)], n=4, flat=.45, smooth=False)
    m.oval("Chest", "gold", (0,-159,1361), (24,10,29))
    m.oval("Chest", "aura", (0,-169,1361), (12,5,17))
    if ember:
        m.stroke("Chest", "trim", [(-191,-65,1488,28), (-74,-148,1497,34),
                                    (16,-147,1461,33), (96,-130,1446,30),(197,-64,1504,31)], flat=.48)

def _limbs(m, s, suffix, ember):
    upper, lower, hand = [part + suffix for part in ("UpperArm","Forearm","Hand")]
    x = s*265
    # Short armored pauldron above a gathered silk sleeve.
    m.loft(upper, "cloth", [(1122,x,0,62,65),(1184,x,0,75,78),(1210,x,0,89,92),
                             (1262,x,0,82,89),(1320,x,0,70,81),(1432,x,0,79,95),
                             (1496,x,0,68,87),(1523,x,0,36,52)], pleat=.066)
    m.loft(upper, "deep", [(1372,x,0,81,99),(1403,x,0,84,104)])
    m.loft(upper, "gold", [(1375,x,0,84,101),(1384,x,0,85,103)])
    for i in range(2):
        z = 1410 + 48*i
        a = 92 + i*8
        m.loft(upper, "ink" if not i else "deep",
               [(z,x,0,a,111),(z+34,x,0,a-4,111),(z+78,x-s*5,0,a-18,90),
                (z+97,x-s*22,0,a-57,54)], n=12, smooth=False)
        m.loft(upper, "gold", [(z-2,x,0,a+2,114),(z+9,x,0,a+1,114)], n=12, smooth=False)
    m.stroke(upper, "gold", [(x-s*59,-76,1480,9),(x,-105,1516,16),
                              (x+s*55,-66,1545,20),(x+s*94,-6,1572 if ember else 1546,2)], flat=.63)
    m.oval(upper, "aura", (x,-119,1496), (12,6,17))
    m.loft(lower, "deep", [(910,x,0,48,47),(1040,x,0,62,60),(1137,x,0,72,69),
                            (1188,x,0,62,64),(1204,x,0,48,44)])
    m.loft(lower, "ink", [(908,x,0,50,49),(968,x,0,57,57),(1088,x,0,69,69),
                           (1118,x,0,75,76)])
    for h, r in ((919,53),(940,57),(1090,72),(1112,76)):
        m.loft(lower, "gold", [(h-5,x,0,r,r),(h+5,x,0,r+1,r+1)])
    m.stroke(lower,"trim",[(x,-55,958,3),(x,-65,1044,34),(x,-70,1082,4)],n=4,flat=.25,smooth=False)
    m.stroke(lower,"gold",[(x,-59,960,2),(x,-77,1048,6),(x,-78,1087,4)],n=4)
    # Curled fingers on the sword arm, open fingers on the off hand.
    m.loft(hand, "skin", [(808,x,3,26,33),(848,x,0,35,48),(884,x,0,33,40),(921,x,0,32,33)], n=14)
    for j in range(4):
        y = j*20-30
        length = (64,81,87,72)[j]
        tip = (x+18,y,843,8) if s == -1 else (x-7,y-16,836-length,6)
        m.stroke(hand, "skin", [(x+s*14,y,857,11),(x+s*18,y,826,12),
                                (x+s*8,y-2,806 if s==-1 else 798,11),tip])
    m.stroke(hand, "skin", [(x,-20,878,16),(x-s*26,-38,850,15),(x-s*21,-28,821,10)])

    leg, shin, foot = [part + suffix for part in ("Thigh","Shin","Foot")]
    x = 108*s
    m.loft(leg,"ink",[(493,x,0,63,68),(559,x,0,76,80),(712,x,0,92,94),(878,x,0,90,102),
                       (966,x,0,89,87),(994,x,0,55,61)], pleat=.04)
    # Split over-tunic keeps the front panels attached to each hip.
    binding = _joint("Pelvis",leg,964,63)
    m.loft(binding,"cloth",[(611,x,-7,102,112),(668,x,-6,99,112),(811,x,0,98,111),
                             (924,x,0,97,113),(980,x,0,89,113),(1012,x,0,68,101)],pleat=.045)
    m.loft(leg,"deep",[(606,x,-7,106,116),(653,x,-7,106,117)],pleat=.048)
    for z in (611,652):
        m.loft(leg,"gold",[(z-4,x,-7,107,118),(z+4,x,-7,107,118)],pleat=.048)
    m.stroke(binding, "trim", [(s*49,-116,1006,16),(s*44,-107,900,18),(s*48,-105,811,18),
                               (s*57,-121,670,17),(s*92,-126,590,1)], flat=.35)
    m.stroke(binding, "gold", [(s*55,-122,1006,4),(s*47,-114,902,4),
                               (s*53,-113,811,4),(s*61,-127,674,4),(s*94,-131,592,1)])
    # Boots with stepped cuffs and turned toes.
    m.loft(shin,"ink",[(72,x,-8,48,53),(128,x,0,51,57),(311,x,14,65,74),(421,x,11,69,75),
                       (483,x,3,75,79),(542,x,0,65,67),(582,x,0,54,55)])
    m.loft(shin,"deep",[(414,x,9,74,80),(475,x,4,82,84)])
    for z,y,r in ((133,0,56),(162,2,58),(420,8,78),(471,5,84)):
        m.loft(shin, "gold", [(z-5,x,y,r,r+4),(z+5,x,y,r,r+4)])
    m.stroke(shin,"gold", [(x,-66,243,1),(x,-72,436,13),(x,-84,506,1)],n=4,flat=.35)
    m.loft(foot,"ink",[(0,x,-61,63,136),(18,x,-65,65,141),(51,x,-65,66,137),
                        (76,x,-54,62,120),(91,x,-33,59,89),(132,x,0,48,56)],n=16)
    m.loft(foot,"gold",[(14,x,-65,67,143),(22,x,-65,67,143)],n=16)
    m.stroke(foot,"deep",[(x,-114,65,43),(x,-164,58,40),(x,-192,62,23),
                            (x,-204,82,3)],flat=.6)


def _tails(m, s, suffix, ember):
    robe, tip = "Robe"+suffix, "RobeTip"+suffix
    transition = _joint(robe,tip,630,134)
    def joint(x,y,z):
        if z > 900:
            return _joint("Pelvis",robe,1010,105)(x,y,z)
        return transition(x,y,z)
    # Pleated long panels stream behind the split over-tunic.
    m.loft(joint, "deep", [(113,s*268,261,18,15),(167,s*229,245,67,29),
                           (258,s*188,236,123,46),(419,s*168,208,132,58),
                           (555,s*155,181,137,67),(646,s*137,160,144,65),
                           (743,s*131,153,136,62),(879,s*123,118,118,61),
                           (980,s*106,85,96,57),(1085,s*90,49,66,40)],n=24,pleat=.12)
    m.stroke(joint, "cloth", [(s*177,41,1058,11),(s*193,44,990,26),(s*214,47,898,32),
                               (s*235,70,756,38),(s*241,92,616,39),(s*260,131,486,47),
                               (s*288,160,299,62),(s*295,205,166,23),(s*306,245,72,1)],flat=.38)
    m.stroke(joint, "gold", [(s*184,38,1053,5),(s*210,43,988,6),(s*238,42,898,5),
                              (s*266,68,756,6),(s*274,91,616,6),(s*302,124,486,6),
                              (s*341,154,299,6),(s*313,203,166,4),(s*306,245,72,1)])
    m.stroke(joint, "trim", [(s*151,64,1043,16),(s*168,67,943,22),(s*236,92,819,25),
                               (s*276,138,731,25),(s*291,160,635,22),(s*326,199,524,24),
                               (s*410,237,478,14),(s*447,260,424,2)],flat=.27)
    m.stroke(joint, "gold", [(s*112,146,1010,6),(s*135,186,864,7),(s*161,227,742,7),
                              (s*170,242,631,6),(s*171,266,513,6),(s*218,281,309,6),
                              (s*260,284,182,2)])

def _head(m, ember):
    b = "Head"
    # Narrow chin, defined cheek planes and a swept brow.
    m.loft(b,"skin", [(1614,0,-60,13,14),(1620,0,-55,26,33),(1639,0,-37,48,60),
                       (1660,0,-18,69,85),(1691,0,-7,80,101),(1705,0,-6,86,102),
                       (1730,0,-4,89,103),(1758,0,-3,92,107),(1790,0,0,95,104),
                       (1820,0,5,84,94),(1850,0,14,58,64),(1860,0,14,36,42)], n=28)
    m.loft(b,"skin",[(1680,0,-101,6,7),(1688,0,-109,10,15),(1695,0,-108,7,12),
                      (1728,0,-101,6,7)],n=10)
    m.stroke(b,"lip", [(-22,-102,1661,1),(-9,-104,1658,1.5),(2,-105,1658,2),
                       (12,-104,1658,1.6),(20,-102,1659,.5)])
    for s in (-1,1):
        # Lids and iris follow the curvature of the face in three dimensions.
        m.stroke(b,"eye",[(s*13,-107,1710,1),(s*25,-105,1713,7),(s*38,-99,1715,10),
                           (s*52,-91,1717,8),(s*64,-81,1721,.6)],flat=.54)
        m.oval(b,"ink",(s*35,-103,1715),(8.5,5.5,10))
        m.oval(b,"trim",(s*35,-107,1713),(5,2.7,5.5),8)
        m.oval(b,"eye",(s*33,-109,1717),(1.9,1.2,2.1),6)
        m.stroke(b,"ink",[(s*12,-108,1710,1),(s*24,-107,1718,2.7),(s*39,-101,1722,3.5),
                           (s*54,-91,1723,4),(s*69,-79,1729,.8)])
        m.stroke(b,"ink",[(s*11,-109,1730,2),(s*25,-107,1734,4),(s*49,-96,1743,5),
                           (s*60,-87,1746,4),(s*71,-80,1744,.6)])
        m.oval(b,"skin",(s*88,-1,1698),(15,17,32))
        m.oval(b,"gold",(s*96,-20,1677),(7,7,8))
        m.stroke(b,"light",[(s*96,-20,1677,2),(s*96,-21,1643,2)])
        m.oval(b,"trim",(s*96,-21,1639),(6,5,11))
    if ember:
        m.stroke(b,"trim",[(0,-111,1734,1),(0,-112,1754,6),(0,-107,1776,1)],n=4,flat=.37)
    # Full back of skull and top hairpiece. A long tied cascade can be posed
    # independently of the head and lower ends have their own follow-through.
    m.loft(b,"hair",[(1635,0,63,54,43),(1680,0,49,91,68),(1755,0,20,103,97),
                      (1797,0,5,107,114),(1846,0,13,94,109),(1870,0,25,63,87),
                      (1886,0,53,42,49)], n=24, pleat=.035)
    m.oval(b,"hair",(0,67,1904),(46,52,53))
    m.loft(b,"gold",[(1868,0,69,58,72),(1887,0,69,56,69),(1894,0,69,61,72)], n=12, smooth=False)
    m.loft(b,"deep",[(1872,0,69,59,73),(1883,0,69,58,72)], n=12, smooth=False)
    m.stroke(b,"light",[(-132,75,1896,1),(-76,75,1895,5),(110,75,1895,5),(127,75,1895,1)])
    m.oval(b,"aura",(108,75,1895),(8,8,8))
    for s in (-1, 1):
        # Crown prongs, long front locks and swept hairline.
        m.stroke(b,"gold",[(s*11,-32,1850,6),(s*28,-17,1892,14),
                            (s*57,4,1927,9),(s*(88 if ember else 62),41,1973 if ember else 1950,1)],
                 n=4,flat=.55,smooth=False)
        m.stroke(b,"hair", [(s*4,-93,1800,21),(s*47,-91,1806,38),(s*77,-60,1783,42),
                             (s*94,-27,1740,26),(s*88,-40,1682,15),(s*84,-69,1596,1)], flat=.86)
        m.stroke(b,"lock",[(s*12,-100,1810,9),(s*35,-106,1790,18),(s*69,-95,1767,18),
                             (s*77,-83,1733,11),(s*86,-79,1666,1)],flat=.68)
        m.stroke(b,"hair",[(s*91,-33,1770,22),(s*110,8,1699,18),
                            (s*94,18,1611,14),(s*122,34,1525,7),(s*146,74,1468,1)])
        for i in range(3):
            m.stroke(b, "lock" if i == 1 else "hair",
                     [(s*(12+23*i),-105+13*i,1814,12),(s*(20+26*i),-78+16*i,1853-9*i,18),
                      (s*(39+17*i),-21,1870-14*i,19),(s*36,74,1881-7*i,13)], flat=.79)
        if ember:
            m.stroke(b,"hair",[(s*9,-97,1827,17),(s*29,-115,1793,19),
                                (s*33,-118,1764,12),(s*13,-122,1713,1)])
        else:
            m.stroke(b,"hair",[(s*6,-98,1827,14),(s*25,-115,1800,18),
                                (s*55,-113,1774,13),(s*72,-113,1724,1)])
        m.stroke(b,"gold",[(s*93,-37,1771,4),(s*105,-9,1788,11),
                            (s*113,36,1822,7),(s*120,88,1849,1)], n=4,flat=.6,smooth=False)
        m.stroke(b,"light",[(s*3,-117,1761,3),(s*43,-114,1779,3),
                             (s*86,-82,1789,4),(s*99,-38,1809,3)])
    m.stroke(b,"gold",[(0,-92,1823,3),(0,-44,1871,22),(0,3,1912,14),
                        (0,51,1968,1)],n=4,smooth=False)
    m.oval(b,"aura",(0,-60,1878),(10,6,16),10)
    m.stroke(b,"gold",[(0,-117,1748,1),(0,-119,1767,11),(0,-115,1784,1)],n=4,flat=.5)
    m.oval(b,"aura",(0,-124,1767),(5,3,8),8)

    transition = _joint("Hair","HairTip",1320,158)
    def cascade(x,y,z):
        if z > 1660:
            return _joint(b, "Hair", 1800, 128)(x,y,z)
        return transition(x,y,z)
    for i in range(-3,4):
        s = i / 3
        m.stroke(cascade, "lock" if i % 3 else "hair",
                 [(s*24,92,1898,15),(s*54,142,1828,24),(s*67,156,1724,28),
                  (s*89,163,1584,27),(s*106,195,1460,30),(s*106,247,1312,26),
                  (s*128,289,1193,21),(s*146,302,1056+abs(i)*39,13),
                  (s*188,354,824+abs(i)*74,1)], flat=.86)
    for s in (-1,1):
        m.stroke(cascade,"trim", [(0,131,1885,9),(s*49,157,1851,14),
                                   (s*81,182,1768,15),(s*121,196,1651,16),
                                   (s*162,225,1510,17),(s*197,280,1440,16),
                                   (s*228,330,1297,16),(s*275,387,1160,2)], flat=.3)


def _jian(m, grip=(-265, 832)):
    # A ridged double-edged straight sword. At rest the hilt points toward
    # positive Y and the edge lies in the vertical plane.
    b = "Sword"
    x, z = grip
    def shaft(paint, y0, y1, radius):
        m.stroke(b, paint, [(x,y0,z,radius),(x,y1,z,radius)], n=12)
    shaft("ink", -135, 205, 17)
    for y in (-126,-107,-87,-67,60,79,98,117,136,155,174):
        shaft("gold",y,y+5,18)
    shaft("light",-128,-101,24)
    shaft("gold",184,201,25)
    m.oval(b,"gold",(x,213,z),(26,24,26))
    m.oval(b,"aura",(x,221,z),(17,18,17))
    for s in (-1,1):
        m.stroke(b, "gold", [(x,-123,z,24),(x,-114,z+s*49,21),
                              (x,-142,z+s*83,13),(x,-190,z+s*105,2)],n=6,smooth=False)
        m.stroke(b, "light", [(x,-144,z,18),(x,-160,z+s*35,10),
                              (x,-223,z+s*60,1)],n=4,smooth=False)
        m.oval(b, "aura", (x+s*24,-129,z),(6,15,15))
    m.shell(b, "steel", [[(x+t*thick,y,z+h*w) for t,h in ((1,0),(0,1),(-1,0),(0,-1))]
                          for y,thick,w in ((-128,10,33),(-206,12,38),(-921,7,23),
                                             (-1049,5,15),(-1120,.5,.5))], smooth=False)
    for s in (-1,1):
        m.stroke(b,"aura",[(x+s*11,-174,z,4),(x+s*12,-205,z,5),
                            (x+s*7,-919,z,3),(x+s*5,-1051,z,.5)],n=4,smooth=False)
        for t in (-1,1):
            m.stroke(b,"gold",[(x+s*13,-156,z,5),(x+s*8,-199,z+t*21,5),
                                (x+s*10,-276,z+t*5,1)],n=4,smooth=False)

def make(variant="jade"):
    """Build one fully skinned sword cultivator in a neutral, pose facing -Y."""
    if variant not in ("jade", "ember"):
        raise ValueError("Choose jade or ember")
    ember = variant == "ember"
    rig = _armature(variant.title())
    m = _Builder()
    _tunic(m, ember)
    for s, suffix in ((1, ".L"), (-1, ".R")):
        _limbs(m, s, suffix, ember)
        _tails(m, s, suffix, ember)
    _head(m, ember)
    _jian(m)
    m.finish(rig, _palette(ember))
    return rig
