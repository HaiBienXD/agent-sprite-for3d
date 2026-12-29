![Agent Sprite For3D — One drawing. Three dimensions. Editable Blender rigs and animated GLB](hero.webp)

<p align="center">
  <a href="#bắt-đầu"><b>Bắt đầu</b></a> &nbsp; · &nbsp;
  <a href="#twin-moons">Twin Moons</a> &nbsp; · &nbsp;
  <a href="../skills/generate3dmodel/SKILL.md">Dựng hình</a> &nbsp; · &nbsp;
  <a href="../skills/generate3danimation/SKILL.md">Hoạt ảnh</a> &nbsp; · &nbsp;
  <a href="../README.md">English</a>
</p>

<table align="center">
<tr>
  <td align="center" width="33%"><a href="../examples/pip/animation.glb"><img src="../examples/pip/Walk.webp" width="260" alt="Mèo phi hành gia Pip bước đi"></a></td>
  <td align="center" width="33%"><a href="../examples/fin/animation.glb"><img src="../examples/fin/Sway.webp" width="260" alt="Cá voi Fin bơi"></a></td>
  <td align="center" width="33%"><a href="../examples/courier/animation.glb"><img src="../examples/courier/Wave.webp" width="260" alt="Robot giao hàng vẫy tay"></a></td>
</tr>
<tr>
  <td align="center"><b>Pip</b><br><a href="../examples/pip/animation.blend">Blender</a> · <a href="../examples/pip/animation.glb">GLB</a></td>
  <td align="center"><b>Fin</b><br><a href="../examples/fin/animation.blend">Blender</a> · <a href="../examples/fin/animation.glb">GLB</a></td>
  <td align="center"><b>Courier</b><br><a href="../examples/courier/animation.blend">Blender</a> · <a href="../examples/courier/animation.glb">GLB</a></td>
</tr>
</table>

<details>
<summary><b>Từ tranh vẽ đến chuyển động của Pip</b></summary>

| Ảnh gốc | Gắn xương | Bước đi | Vẫy tay |
| :---: | :---: | :---: | :---: |
| ![Pip](../examples/pip/pip.png) | ![Xương của Pip](../examples/pip/rig.png) | ![Đi bộ](../examples/pip/Walk.webp) | ![Vẫy tay](../examples/pip/Wave.webp) |

Chạy lệnh này từ thư mục gốc của dự án để dựng lại Pip.

```sh
python skills/generate3danimation/scripts/forge3d.py image examples/pip/pip.png --output-dir outputs/pip --preview Walk
```

</details>

## Twin Moons

[![Tuyết Lan và Hồng Liên giao kiếm dưới trăng, ngự kiếm và triệu hồi kiếm trận](../examples/gnm/duel.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4)

<p align="center">
  <a href="https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4"><b>Xem phim có âm thanh · 1080p</b></a> &nbsp; · &nbsp;
  <a href="../examples/gnm/duel.blend">Cảnh Blender</a> &nbsp; · &nbsp;
  <a href="../examples/gnm/duel.glb">GLB có hoạt ảnh</a>
</p>

Từ hai tranh chính diện, Tuyết Lan và Hồng Liên bước vào trận đấu dài 7,5 giây. Mỗi nhân vật có 66 xương và 68 điều khiển nét mặt. Mở Blender ở khung hình **17** để chỉnh lần chạm kiếm đầu tiên. Bản GLB giữ chuyển động đồng bộ của cả hai. Sân đấu, góc máy và hiệu ứng phép thuật nằm trong file Blender.

[![Áo gấm thêu mây và phượng, giáp vai và khóa đai đính đá của hai kiếm tu](../examples/gnm/outfit-silk.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4)

| Muốn chỉnh | Mở file |
| --- | --- |
| Nhân vật riêng | [Tuyết Lan](../examples/gnm/fighter-a.glb) · [Hồng Liên](../examples/gnm/fighter-b.glb) · [Xoay 360°](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4) |
| Trang phục | [Tủ đồ Blender](../examples/gnm/wardrobe.blend) · [Bốn lớp trang phục](../examples/gnm/outfit-layers.webp) · [Góc sau](../examples/gnm/outfit-back.webp) |
| Dáng người, mặt và tóc | [Tư thế nghỉ](../examples/gnm/figure.blend) · [Điều khiển nét mặt](../examples/gnm#edit-the-performance) · [Chỉnh tóc](../examples/gnm#shape-the-hair) |

Ảnh trang phục, vòng xoay 360°, tủ đồ và file tư thế nghỉ vẫn là bản may trước. Trận đấu và hai file nhân vật dùng trang phục mới nhất.

### Bộ chiêu kiếm

[![Tuyết Lan vào thế thủ, ra ba nhát kiếm liền với một vòng xoay rồi chạy, tóc và tà áo bay phía sau](../examples/gnm/moves/moves.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/moves/moves.mp4)

<p align="center">
  <a href="https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/moves/moves.mp4"><b>Xem đủ năm động tác</b></a> &nbsp; · &nbsp;
  <a href="../examples/gnm/moves/animation.blend">Blender</a> &nbsp; · &nbsp;
  <a href="../examples/gnm/moves/animation.glb">GLB có hoạt ảnh</a>
</p>

Một nhân vật với năm động tác: đứng nghỉ, đi, thế thủ, chạy và combo ba nhát. Tóc, tà áo, vạt váy và vai giáp chuyển động theo từng chiêu. Thêm `--sword` khi dựng một người từ ảnh để có cùng bộ chiêu.

## Bắt đầu

Cài Python 3.10 trở lên và Blender có bộ xuất glTF. [Tải dự án](https://github.com/HaiBienXD/agent-sprite-for3d/archive/refs/heads/main.zip), giải nén rồi mở terminal ở thư mục gốc. Mỗi lần chạy hãy chọn một thư mục đầu ra mới.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --human --design examples/gnm/design.json --silk --output-dir outputs/gnm
```

Mở `outputs/gnm/duel.blend` rồi nhấn **Space** để xem, hoặc nhập `duel.glb` vào game. Thêm `--video` để xuất phim có âm thanh bằng FFmpeg. Dữ liệu khuôn mặt có sẵn nên có thể dựng lại bản mẫu ngoại tuyến. Để dựng khuôn mặt mới từ nhiều góc, xem [hướng dẫn cài công cụ và trọng số](../skills/generate3danimation/references/face-workflow.md).

## Dùng ảnh của bạn

Chọn ảnh toàn thân nhìn thẳng, hai tay tách khỏi thân và hai chân có khoảng trống. Với ảnh mới, hãy tạo [thiết kế riêng](../skills/generate3danimation/references/humans.md). File thiết kế mẫu đã gắn sẵn khuôn mặt Tuyết Lan và Hồng Liên.

```sh
python skills/generate3dmodel/scripts/forge_model.py image hero.png --human --output-dir outputs/model
python skills/generate3danimation/scripts/forge3d.py image hero.png --human --output-dir outputs/hero
python skills/generate3danimation/scripts/forge3d.py image hero.png --human --sword --output-dir outputs/hero-moves
python skills/generate3danimation/scripts/forge3d.py duel hero.png rival.png --human --silk --output-dir outputs/fight
```

Nếu dùng trợ lý AI, chép cả hai [thư mục skill](../skills) cạnh nhau. Mở phiên mới, đính kèm hai ảnh và thử yêu cầu sau.

> Dùng $generate3danimation dựng hai nhân vật từ ảnh, gắn xương và cho họ đấu kiếm kiểu tu tiên. Giữ riêng từng lớp trang phục, xuất cảnh Blender và GLB có hoạt ảnh.

<details>
<summary><b>Chỉnh trang phục, tóc và khuôn mặt trong Blender</b></summary>

- Trong `wardrobe.blend`, mở **Silk** để sửa cổ áo, thân áo, tay áo, váy và tà sau. **Metalwork** chứa giáp, đai và ủng. Trong `duel.blend`, chỉnh `Robe.L`, `Robe.R`, `RobeTip.L` và `RobeTip.R` để đổi chuyển động của tà.
- Trong `figure.blend`, bật **Battle dress** để hiện trang phục. Chọn **Hair** để sửa dáng tóc hoặc **Strands** để chỉnh mật độ và độ dày. Nhấn **F12** để xem đủ sợi bằng Cycles.
- Trong `duel.blend`, chọn **Fighter.A Portrait** hoặc **Fighter.B Portrait** rồi mở **Object Data Properties → Shape Keys**. Theo dõi khung hình 20–28 để chỉnh chớp mắt.
- Các file Blender độc lập với nhau. Những chi tiết khuất trong ảnh được ước lượng. Trang phục chuyển động theo xương nên đôi khi cần chỉnh thêm ở các tư thế gập sâu.

</details>

## Giấy phép

[Mã nguồn và nội dung gốc theo MIT](../LICENSE) · [Ghi công GNM](../examples/gnm/NOTICE.md) · [Apache 2.0](../examples/gnm/Apache-2.0.txt) · [Dữ liệu cơ thể MakeHuman CC0](../skills/generate3danimation/assets/figure)

[Ảnh nguồn](artwork.md) · [Các cách dựng khác](workflows.md) · [Kho bản cũ](archive.md)
