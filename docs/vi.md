# Agent Sprite For3D

[English](../README.md) · [Tải cả dự án](https://github.com/HaiBienXD/agent-sprite-for3d/archive/refs/heads/main.zip) · [Xem phim có âm thanh](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/duel/duel.mp4)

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
- Công cụ ước lượng độ dày và màu mặt sau từ một ảnh. Đổi `--depth` hoặc sửa trực tiếp trong Blender nếu cần. Hai kiếm tu trong phim được dựng riêng bằng mã 3D.
- Chọn thư mục đầu ra mới cho mỗi lần chạy. Nếu máy có nhiều bản Blender, đặt biến môi trường `BLENDER_BIN` trỏ đến file thực thi cần dùng. Đã kiểm thử trên Windows với Blender 3.6.23, 4.5.2 và 5.1.2.

Xem thêm [cách viết chuyển động riêng](../skills/generate3danimation/references/motion.md) và [giấy phép MIT](../LICENSE).
