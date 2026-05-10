# 图片压缩工具

这是一个 Windows 桌面应用，用于批量压缩图片大小。

功能：

- 添加单张或多张图片
- 添加整个图片文件夹，支持直接拖拽图片或文件夹到窗口
- 自由设置目标大小范围，例如 150 到 200 KB
- 支持 JPEG、WEBP、PNG 输出
- 支持压缩前后预览
- 支持压缩模式：优先清晰、平衡、优先小体积、严格范围
- 可限制最大边长，便于把超大图片压到指定范围
- 压缩结果保存到指定文件夹

源码入口：`image_compressor_app.py`

打包命令：

```powershell
python -m PyInstaller --clean --onefile --windowed --name ImageCompressor --icon "E:\application\logo.ico" --add-data "logo.png;." --add-data "logo.ico;." --collect-data tkinterdnd2 image_compressor_app.py
```

打包完成后，可执行文件位于 `dist\ImageCompressor.exe`。

说明：JPEG 和 WEBP 会通过调整质量与尺寸尽量落入目标范围。PNG 是无损格式，可压缩空间较小，可能只能接近目标大小。
