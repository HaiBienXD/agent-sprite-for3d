# Agent Sprite For3D

[English](../README.md) · [Tải cả dự án](https://github.com/HaiBienXD/agent-sprite-for3d/archive/refs/heads/main.zip) · [Xem phim có âm thanh](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/duel/duel.mp4)

## Trang phục tu tiên

[![Áo gấm trắng xanh thêu mây và áo đỏ thẫm thêu phượng](../examples/gnm/outfit-silk.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4)

**[Chỉnh trang phục trong Blender](../examples/gnm/wardrobe.blend)** · [Bốn bước mặc đồ](../examples/gnm/outfit-layers.webp) · [Mặt trước](../examples/gnm/outfit-pair.webp) · [Mặt sau](../examples/gnm/outfit-back.webp) · [Xoay 360°](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4) · [Đấu kiếm](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4) · [GLB](../examples/gnm/duel.glb)

Mở **wardrobe.blend** để xem cả hai bộ trang phục. Trong Outliner, mở tên nhân vật rồi chọn từng nhóm. **Silk** chứa thân áo, cổ giao lĩnh, tay áo, vạt ngắn và hai tà sau. **Metalwork** chứa khóa đai, giáp vai, giáp cổ tay và ủng. Muốn chỉnh chuyển động, mở **duel.blend** rồi chọn bốn xương `Robe.L`, `Robe.R`, `RobeTip.L` và `RobeTip.R`. Thay đổi ở file trưng bày chỉ lưu trong file đó.

Với ảnh mới, thêm mục `attire` vào [thiết kế từng nhân vật](../examples/gnm/design.json). Chọn `cloud` cho mây và sen hoặc `flame` cho lửa và phượng. `folds` điều chỉnh độ nhăn từ 0 đến 1,5. `train` điều chỉnh chiều dài tà sau từ 0 đến 1. Đặt bằng 0 để bỏ tà. Dùng `--silk` khi dựng cảnh đấu để tạo chuyển động tà áo.

Hình dáng tà sau và lớp lót được suy ra từ tranh chính diện. Trang phục chuyển động theo xương nên có thể cần chỉnh thêm khi nhân vật co chân hoặc xoay mạnh.

## Tóc theo từng sợi

Đoạn xoay tóc giữ lại trang phục ở bước dựng tóc trước đây.

[![Vòng xoay 360° nhìn rõ ngôi tóc, búi tóc và đuôi ngựa](../examples/gnm/hair-turn.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/hair.mp4)

**[Chải từng sợi trong Blender](../examples/gnm/hair.blend)** · [Ảnh 2560 × 1440](../examples/gnm/hair.webp) · [Cận cảnh từng sợi](../examples/gnm/hair-detail.webp) · [Mở cảnh Blender](../examples/gnm/duel.blend) · [Xem trận đấu](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4) · [Tải GLB có hoạt ảnh](../examples/gnm/duel.glb)

Tóc bạc của Tuyết Lan buông thành nhiều lớp. Hồng Liên buộc tóc cao, phần đuôi vung theo mỗi lần xoay người. Ảnh cận cảnh dùng 36.448 sợi cho Tuyết Lan và 41.440 sợi cho Hồng Liên.

Muốn sửa riêng từng sợi, mở **hair.blend** và chọn **Tuyết Lan • Strands** hoặc **Hồng Liên • Strands**. Vào **Sculpt Mode** rồi dùng cọ **Comb** để chải. Đây là bản tĩnh. Những chỉnh sửa trong file này chỉ áp dụng cho ảnh chân dung.

Để sửa tóc trong chuyển động, làm theo các bước sau.

1. Mở [figure.blend](../examples/gnm/figure.blend) để xem tóc ở tư thế nghỉ, hoặc [duel.blend](../examples/gnm/duel.blend) để sửa trực tiếp cảnh đấu. Trong **Hair**, chọn nhóm đỉnh `Select Forelocks` để sửa mái, `Select Knot` để sửa búi hoặc `Select Lengths` để sửa phần tóc dài. Giữ nguyên số đỉnh và cách nối các đỉnh.
2. Chọn **Fighter.A Strands** hoặc **Fighter.B Strands**. Trong **Individual strands**, chỉnh **Strands per guide** để đổi mật độ và **Radius** để đổi độ dày. Khi xoay khung nhìn, Blender chỉ hiện tối đa hai sợi trên mỗi đường dẫn. Nhấn **F12** để xem đủ sợi bằng Cycles.
3. Với nhân vật mới, thêm `"groom": {"strands": 32}` vào [thiết kế](../examples/gnm/design.json). Chỉnh [ngôi, độ phồng, chiều dài và độ gợn](../skills/generate3danimation/references/humans.md#fit-the-hair) riêng cho từng người. Thêm `--silk` khi dựng trận đấu để tóc dài chuyển động theo đầu.

Bản GLB mang theo sáu xương tóc mỗi người, lọn tóc có vân và các sợi mảnh dựng bằng lưới. Lớp sợi dày dùng riêng cho Blender 4.0 trở lên.

## Dựng thân người theo nhân vật

[![Tuyết Lan mặc giáp và ba góc nhìn khi chỉ mặc đồ tập](../examples/gnm/tuyet-lan/figure.webp)](../examples/gnm/tuyet-lan/figure.webp)

[![Hồng Liên mặc giáp và ba góc nhìn khi chỉ mặc đồ tập](../examples/gnm/hong-lien/figure.webp)](../examples/gnm/hong-lien/figure.webp)

**[Mở file chỉnh dáng trong Blender](../examples/gnm/figure.blend)** · [Xem toàn thân 360°](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4) · [Cảnh đấu kiếm](../examples/gnm/duel.blend)

Mở `figure.blend` để chỉnh hai bộ xương ở tư thế nghỉ. Trong Outliner, mở nhóm Tuyết Lan hoặc Hồng Liên rồi đánh dấu **Battle dress** để mặc trang phục. Có thể tắt riêng tóc, áo, quần, giáp hoặc phụ kiện. Phần vai, thân, hông và chân dùng chung một lưới có lớp đồ tập che kín. Cổ tay nối với bàn tay có năm ngón và 15 xương ngón tay mỗi bên.

Trong `design.json`, thêm `"anatomy": {}` để bật thân người trưởng thành. Chỉnh `frame`, `muscle`, `lean`, `waist` và `hips` riêng cho từng nhân vật theo [bảng thông số](../skills/generate3danimation/references/humans.md#fit-the-body-before-the-outfit). Bật `"brocade": true` để thêm nẹp áo và thêu nổi. Dữ liệu hình thể [MakeHuman CC0](../skills/generate3danimation/assets/figure) đã có trong skill. Tỷ lệ dưới trang phục và hình dáng mặt sau được ước lượng từ tranh gốc.

## Dựng khuôn mặt 3D từ năm góc

Đoạn dưới ghi lại giai đoạn dựng mặt, trước khi cập nhật tóc và trang phục.

[![Cận cảnh hai gương mặt GNM khi xoay góc máy và chớp mắt](../examples/gnm/turn.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/turn.mp4)

**[Xem trận đấu 1080p](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4)** · [Blender](../examples/gnm/duel.blend) · [GLB hoạt ảnh](../examples/gnm/duel.glb) · [Tuyết Lan](../examples/gnm/fighter-a.glb) · [Hồng Liên](../examples/gnm/fighter-b.glb)

Mỗi nhân vật có một ảnh chính diện, hai ảnh góc ba phần tư và hai ảnh nghiêng. AI tạo các góc nhìn này từ [chân dung gốc](../examples/human/portraits.png), nên hình dáng ở những góc khuất là ước lượng. GNM dựng riêng từng đầu. Mỗi đầu có bản đồ màu da 2K, hai mắt xoay độc lập và 68 điều khiển biểu cảm. Trong Blender, chọn `Fighter.A Portrait` hoặc `Fighter.B Portrait`, mở **Object Data Properties → Shape Keys** để chỉnh mắt, lông mày, môi và hàm.

Repo có sẵn [mười ảnh và dữ liệu khuôn mặt](../examples/gnm). Chạy từ thư mục gốc để dựng lại trận đấu mà không cần tải trọng số.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --human --design examples/gnm/design.json --silk --output-dir outputs/gnm
```

Để dựng khuôn mặt mới, dùng [hướng dẫn GNM](../skills/generate3danimation/references/face-workflow.md). Khi chia sẻ lại các model này, giữ kèm [thông tin bản quyền GNM](../examples/gnm/NOTICE.md).

## Dựng người 3D theo từng lớp

[![Tuyết Lan và Hồng Liên giao kiếm dưới trăng](../examples/human/duel.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/human/duel.mp4)

**[Xem bản dựng từ ảnh chân dung ở 1080p](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/human/duel.mp4)** · [Cảnh Blender](../examples/human/duel.blend) · [GLB đấu đôi](../examples/human/duel.glb) · [Tuyết Lan](../examples/human/fighter-a.glb) · [Hồng Liên](../examples/human/fighter-b.glb)

![Tuyết Lan và Hồng Liên chuyển ánh nhìn, chớp mắt](../examples/human/gaze.webp)

[Chân dung và thế tay cận cảnh](../examples/human/details.webp) · [Ghép đầu 3D từ năm góc ảnh](../skills/generate3danimation/references/face-workflow.md)

Tuyết Lan đeo giáp cánh sen, Hồng Liên đeo giáp cánh phượng. Phần giáp gắn với cánh tay, cổ áo gấp nếp theo thân. Mở cảnh Blender ở khung **1** và **108** để xem hai thế kết ấn, hoặc khung **17** để xem lúc hai lưỡi kiếm chạm nhau.

![Cùng một model Hồng Liên khi lần lượt bật tóc, quần áo, giáp và trang sức](../examples/human/hong-lien.webp)

Gửi cho trợ lý hai ảnh toàn thân chính diện, mặt rõ, tay và chân tách nhau trên nền trơn. Có thể dùng yêu cầu sau.

> Dùng $generate3danimation đọc từng ảnh, viết design.json theo trang phục và kiểu tóc, rồi dựng hai nhân vật bằng --human. Tách tóc, quần áo và phụ kiện. Dựng dáng người trước, chỉnh hàm và sống mũi theo từng gương mặt rồi mới thêm tóc, cổ áo và giáp. Cho ngón tay ôm chuôi kiếm. Cho hai người đấu kiếm tu tiên rồi xuất Blender, GLB và video.

Mỗi kiếm tu có **15 phần lưới và 62 xương**, gồm 30 xương ngón tay và 9 xương điều khiển hàm, nhãn cầu, mí mắt và chân mày. Trong Outliner, tìm `Fighter.B` rồi thử ẩn `Hair`, `Crown` hoặc `Tunic`. Ở khung 17, tay phải nắm kiếm. Đến khung 60 bàn tay mở ra. Ở khung 130, tay trái kết ấn.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --human --design examples/human/design.json --silk --output-dir outputs/kiem-tu
```

Thêm `--video` để render phim. Có thể bỏ [tệp thiết kế](../examples/human/design.json) để công cụ tự ước lượng. Nếu chỉ có một người, dùng `image nhan-vat.png --human --output-dir outputs/nhan-vat` với skill hoạt ảnh để giữ 53 xương hoặc với skill dựng model để lấy các lưới tĩnh. [Hướng dẫn viết thiết kế](../skills/generate3danimation/references/humans.md) liệt kê các kiểu tóc, phụ kiện và tỷ lệ hỗ trợ.

Mỗi nhân vật có thể bắt đầu từ một ảnh toàn thân. Bản demo dùng thêm [ảnh chân dung](../examples/human/portraits.png) tạo từ hai tranh gốc để giữ nét khi quay gần. Đặt mốc mắt, mũi, môi và cằm trong `design.json` để khớp màu lên khối mặt 3D. Bật `"eye_rig": true` để dựng hai nhãn cầu riêng với xương `Eye.L` và `Eye.R`. Mỗi nhân vật sẽ nhìn theo đối thủ trong cảnh đấu. Khi dùng `--silk`, tóc dài xõa (`cascade`) hoặc đuôi ngựa (`ponytail`) cũng chuyển động theo xương. [So sánh bản cũ bên trái và bản mới bên phải](../examples/human/before-after.webp).

Nếu bạn có đầu dựng từ `face_workflow`, dùng `"face": {"work":"head-a"}` trong tệp thiết kế. Có thể nạp thêm màu da, mống mắt và các hình dạng biểu cảm OpenXR. [Hướng dẫn dựng mặt từ năm góc](../skills/generate3danimation/references/face-workflow.md) mô tả cách chuẩn bị dữ liệu và đặt tệp. Phần mềm dựng mặt và trọng số GNM cần cài riêng. Bản demo dùng ảnh chân dung.

Ảnh cung cấp mốc cơ thể, màu và họa tiết. Kiểu tóc phía sau, độ sâu khuôn mặt và ngón tay bị khuất được suy ra. Mẫu áo cơ bản có thể cần chỉnh lại khi ảnh có áo choàng dài, vũ khí che người hoặc trang phục bất đối xứng.

## Hai ảnh thành một trận đấu

![Tuyết Lan và Hồng Liên ngự kiếm trên sân hoa đào](../examples/twin-moons/duel.webp)

[Phim Full HD có âm thanh](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/twin-moons/duel.mp4) · [Cảnh Blender](../examples/twin-moons/duel.blend) · [GLB đấu đôi](../examples/twin-moons/duel.glb) · [Thông tin hai bộ xương](../examples/twin-moons/duel.json)

| Nhân vật | Ảnh đầu vào | Model 3D có xương |
| --- | --- | --- |
| Tuyết Lan | [PNG](../examples/twin-moons/tuyet-lan.png) | [GLB](../examples/twin-moons/fighter-a.glb) |
| Hồng Liên | [PNG](../examples/twin-moons/hong-lien.png) | [GLB](../examples/twin-moons/fighter-b.glb) |

Cài hai skill cạnh nhau như hướng dẫn bên dưới. Đính kèm mỗi nhân vật một ảnh và gửi yêu cầu sau.

> Dùng $generate3danimation dựng 3D hai nhân vật trong ảnh, gắn xương và cho họ đấu kiếm kiểu tu tiên như Twin Moons. Xuất video có âm thanh, cảnh Blender và GLB.

Hoặc chạy lệnh sau từ thư mục dự án với Python 3.10 trở lên và Blender có bộ xuất glTF.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --depth 1.2 --silk --output-dir outputs/twin-moons --video
```

Đổi hai đường dẫn thành ảnh của bạn. Ảnh đầu là nhân vật bên trái khi giao kiếm, ảnh sau là đối thủ bên phải. Hai bên đổi vị trí khi bay qua nhau. Độ dày và phần khuất được ước lượng từ từng ảnh.

- Dùng ảnh toàn thân, nền trơn hoặc trong suốt, tay chân tách rõ. Thêm `--shape biped biped` nếu cả hai bắt buộc phải cầm kiếm. Khi chọn tự động, hình liền khối có thể được gắn chuỗi xương để bay và điều khiển phi kiếm từ xa.
- `--silk` thêm tà áo, dải lụa trên tóc và lặp họa tiết áo ra sau lưng. Bỏ tùy chọn này nếu muốn giữ nguyên trang phục.
- `--video` cần FFmpeg có libx264 và AAC. Đặt `FFMPEG_BIN` trỏ đến file thực thi nếu cần. Bỏ tùy chọn này để xuất nhanh model, chuyển động và cảnh Blender.
- Ảnh được nhúng vào file đầu ra. Kiểm tra quyền sử dụng trước khi chia sẻ. [Giấy phép MIT](../LICENSE) của dự án áp dụng cho mã nguồn, tài liệu và các tài nguyên mẫu gốc trong phạm vi quyền của dự án.

![Thanh Ngọc và Xích Diệm đấu kiếm dưới trăng](../examples/duel/duel.webp)

## Dựng lại trận đấu tu tiên

Thanh Ngọc và Xích Diệm giao kiếm trên đài, ngự kiếm đuổi nhau rồi tung trận pháp 13 phi kiếm. Tải [cảnh Blender](../examples/duel/duel.blend) để sửa góc máy, đòn đánh, ánh sáng và hiệu ứng. Muốn dùng trong game, tải [GLB chuyển động của cả hai](../examples/duel/duel.glb) hoặc lấy riêng model có xương của [Thanh Ngọc](../examples/duel/jade/model.glb) và [Xích Diệm](../examples/duel/ember/model.glb).

Cài Python 3.10 trở lên và Blender có bộ xuất glTF. Giải nén dự án, mở terminal trong thư mục có file README và chạy lệnh sau.

```sh
python skills/generate3danimation/scripts/forge3d.py duel --output-dir outputs/duel
```

Mở `outputs/duel/duel.blend`, về khung hình 1 rồi nhấn Space. Thử dừng ở khung 17, 64 hoặc 148. Bản GLB chứa hai bộ xương và chuyển động đồng bộ của nhân vật. Sân đấu, camera và phép thuật nằm trong file Blender. [Hướng dẫn chỉnh chiêu và xuất video](../examples/duel/README.md).

## Dùng ảnh của bạn

Chép hai thư mục [generate3dmodel](../skills/generate3dmodel) và [generate3danimation](../skills/generate3danimation) cạnh nhau trong thư mục skill của trợ lý AI. Mở phiên mới, gửi kèm ảnh và thử yêu cầu sau.

> Dùng $generate3danimation dựng model 3D từ ảnh này, gắn xương, tạo chuyển động, kiểm tra các khớp và xuất bản xem trước cùng file Blender và GLB.

Chỉ muốn tạo model tĩnh thì gọi `$generate3dmodel`. Bạn cũng có thể chạy trực tiếp mà không cần tài khoản AI hoặc API key. Thay đường dẫn ảnh mẫu trong mỗi lệnh bằng đường dẫn của bạn.

```sh
python skills/generate3dmodel/scripts/forge_model.py image examples/pip/pip.png --output-dir outputs/model
python skills/generate3danimation/scripts/forge3d.py image examples/pip/pip.png --output-dir outputs/pip --preview Walk
```

| Ảnh gốc | Gắn xương | Bước đi | Vẫy tay |
| :---: | :---: | :---: | :---: |
| ![Pip](../examples/pip/pip.png) | ![Khung xương](../examples/pip/rig.png) | ![Đi bộ](../examples/pip/Walk.webp) | ![Vẫy tay](../examples/pip/Wave.webp) |

- Ảnh tốt nhất có một nhân vật toàn thân, nền trong suốt hoặc nền trơn tương phản. Để có bộ xương 16 khớp, dùng dáng đứng chính diện, tay tách khỏi thân và hai chân có khe hở.
- Với cá, linh vật hoặc hình dáng khác, công cụ có thể tự gắn chuỗi bốn xương và tạo Idle, Sway. Dùng `--preview Idle` nếu chưa biết loại xương. Với cánh, đuôi và nhiều chân, xem [cách đặt xương riêng](../skills/generate3danimation/references/fitting.md).
- Công cụ ước lượng độ dày và màu mặt sau từ một ảnh. Đổi `--depth` hoặc sửa trực tiếp trong Blender nếu cần. Hai kiếm tu của Moonlit Duel được dựng riêng bằng mã 3D. Twin Moons dựng hình từ hai ảnh đầu vào.
- Chọn thư mục đầu ra mới cho mỗi lần chạy. Nếu máy có nhiều bản Blender, đặt biến môi trường `BLENDER_BIN` trỏ đến file thực thi cần dùng. Đã kiểm thử trên Windows với Blender 3.6.23, 4.5.2 và 5.1.2.

Xem thêm [cách viết chuyển động riêng](../skills/generate3danimation/references/motion.md) và [giấy phép MIT](../LICENSE).
