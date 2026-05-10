import threading
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import sys
from tkinter import (
    BOTH,
    END,
    LEFT,
    RIGHT,
    X,
    Button,
    Entry,
    Frame,
    Label,
    LabelFrame,
    Listbox,
    StringVar,
    filedialog,
    messagebox,
    ttk,
)

from PIL import Image, ImageOps, ImageTk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:
    DND_FILES = None
    TkinterDnD = None


SUPPORTED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
}

MODE_LABELS = {
    "balanced": "平衡",
    "clarity": "优先清晰",
    "small": "优先小体积",
    "strict": "严格范围",
}

MODE_VALUES = {label: key for key, label in MODE_LABELS.items()}


@dataclass
class CompressOptions:
    min_bytes: int
    max_bytes: int
    max_side: int
    output_format: str
    output_dir: Path
    quality_mode: str


@dataclass
class CompressResult:
    output_path: Path
    output_size: int
    original_size: int
    width: int
    height: int
    in_range: bool


class ImageCompressorApp:
    def __init__(self, root) -> None:
        self.root = root
        self.root.title("图片压缩工具")
        self.root.geometry("1060x720")
        self.root.minsize(920, 620)

        self.files: list[Path] = []
        self.results: dict[Path, CompressResult] = {}
        self.window_icon_photo = None
        self.original_photo = None
        self.compressed_photo = None

        self.min_kb = StringVar(value="150")
        self.max_kb = StringVar(value="200")
        self.max_side = StringVar(value="3000")
        self.output_format = StringVar(value="JPEG")
        self.quality_mode = StringVar(value=MODE_LABELS["balanced"])
        self.output_dir = StringVar(value=str(Path.cwd() / "compressed"))
        self.status = StringVar(value="请选择图片，或把图片拖到窗口里。")
        self.original_info = StringVar(value="未选择图片")
        self.compressed_info = StringVar(value="压缩后会显示在这里")

        self.setup_window_icon()
        self.build_ui()
        self.enable_drag_and_drop()

    def setup_window_icon(self) -> None:
        try:
            ico_path = resource_path("logo.ico")
            if ico_path.exists():
                self.root.iconbitmap(str(ico_path))
                return
        except Exception:
            pass

        try:
            logo_path = resource_path("logo.png")
            if not logo_path.exists():
                return
            logo_image = Image.open(logo_path)
            self.window_icon_photo = ImageTk.PhotoImage(logo_image)
            self.root.iconphoto(True, self.window_icon_photo)
        except Exception:
            pass

    def build_ui(self) -> None:
        self.root.configure(bg="#f5f6f1")

        container = Frame(self.root, bg="#f5f6f1", padx=18, pady=18)
        container.pack(fill=BOTH, expand=True)

        header = Frame(container, bg="#f5f6f1")
        header.pack(fill=X)
        title_box = Frame(header, bg="#f5f6f1")
        title_box.pack(side=LEFT, fill=X, expand=True)
        Label(
            title_box,
            text="图片压缩工具",
            bg="#f5f6f1",
            fg="#15201c",
            font=("Microsoft YaHei UI", 22, "bold"),
        ).pack(anchor="w")
        Label(
            title_box,
            text="本地批量压缩图片，可设置目标大小范围，支持拖拽、预览和压缩模式。",
            bg="#f5f6f1",
            fg="#68746e",
            font=("Microsoft YaHei UI", 10),
        ).pack(anchor="w", pady=(4, 12))

        main = Frame(container, bg="#f5f6f1")
        main.pack(fill=BOTH, expand=True)

        left = Frame(main, bg="#f5f6f1")
        left.pack(side=LEFT, fill=BOTH, expand=True)

        actions = Frame(left, bg="#f5f6f1")
        actions.pack(fill=X, pady=(0, 12))
        Button(actions, text="添加图片", command=self.add_files, width=14).pack(side=LEFT)
        Button(actions, text="添加文件夹", command=self.add_folder, width=14).pack(side=LEFT, padx=8)
        Button(actions, text="清空列表", command=self.clear_files, width=14).pack(side=LEFT)

        list_frame = LabelFrame(left, text="图片列表，可直接拖入图片", bg="#f5f6f1", fg="#15201c", padx=8, pady=8)
        list_frame.pack(fill=BOTH, expand=True)
        self.file_list = Listbox(
            list_frame,
            height=12,
            activestyle="none",
            bg="#ffffff",
            fg="#15201c",
            selectbackground="#177c65",
            selectforeground="#ffffff",
            font=("Microsoft YaHei UI", 9),
        )
        self.file_list.pack(side=LEFT, fill=BOTH, expand=True)
        self.file_list.bind("<<ListboxSelect>>", self.on_select_file)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.file_list.yview)
        scrollbar.pack(side=RIGHT, fill="y")
        self.file_list.configure(yscrollcommand=scrollbar.set)

        options = Frame(left, bg="#ffffff", padx=14, pady=14, highlightthickness=1, highlightbackground="#d9dfd6")
        options.pack(fill=X, pady=14)

        self.add_labeled_entry(options, "最小 KB", self.min_kb, 0, 0)
        self.add_labeled_entry(options, "最大 KB", self.max_kb, 0, 2)
        self.add_labeled_entry(options, "最大边长 px", self.max_side, 1, 0)

        Label(options, text="输出格式", bg="#ffffff", fg="#15201c").grid(row=1, column=2, sticky="w", padx=(18, 8), pady=8)
        ttk.Combobox(
            options,
            textvariable=self.output_format,
            values=("JPEG", "WEBP", "PNG"),
            state="readonly",
            width=16,
        ).grid(row=1, column=3, sticky="ew", pady=8)

        Label(options, text="压缩模式", bg="#ffffff", fg="#15201c").grid(row=2, column=0, sticky="w", pady=8)
        ttk.Combobox(
            options,
            textvariable=self.quality_mode,
            values=tuple(MODE_LABELS.values()),
            state="readonly",
            width=16,
        ).grid(row=2, column=1, sticky="ew", padx=(8, 0), pady=8)

        Label(options, text="保存位置", bg="#ffffff", fg="#15201c").grid(row=3, column=0, sticky="w", pady=8)
        Entry(options, textvariable=self.output_dir).grid(row=3, column=1, columnspan=2, sticky="ew", padx=(8, 8), pady=8)
        Button(options, text="选择", command=self.choose_output_dir, width=10).grid(row=3, column=3, sticky="e", pady=8)

        for col in range(4):
            options.columnconfigure(col, weight=1 if col in (1, 3) else 0)

        bottom = Frame(left, bg="#f5f6f1")
        bottom.pack(fill=X)
        self.compress_button = Button(
            bottom,
            text="开始压缩",
            command=self.start_compress,
            bg="#177c65",
            fg="#ffffff",
            activebackground="#0f604e",
            activeforeground="#ffffff",
            relief="flat",
            width=18,
            height=2,
        )
        self.compress_button.pack(side=LEFT)
        Label(bottom, textvariable=self.status, bg="#f5f6f1", fg="#68746e", anchor="w").pack(
            side=LEFT, fill=X, expand=True, padx=(14, 0)
        )
        Label(
            container,
            text="Designed by Polaris",
            bg="#f5f6f1",
            fg="#8a948f",
            font=("Microsoft YaHei UI", 9),
        ).pack(anchor="e", pady=(10, 0))

        preview = Frame(main, bg="#f5f6f1", padx=0)
        preview.pack(side=RIGHT, fill=BOTH, padx=(18, 0))
        preview.columnconfigure(0, weight=1)
        preview.rowconfigure(0, weight=1)
        preview.rowconfigure(1, weight=1)

        self.original_image_label, _ = self.create_preview_box(
            preview,
            "原图预览",
            self.original_info,
            0,
        )
        self.compressed_image_label, _ = self.create_preview_box(
            preview,
            "压缩后预览",
            self.compressed_info,
            1,
        )

    def create_preview_box(self, parent: Frame, title: str, info_var: StringVar, row: int):
        box = LabelFrame(parent, text=title, bg="#f5f6f1", fg="#15201c", padx=10, pady=10)
        box.grid(row=row, column=0, sticky="nsew", pady=(0, 12 if row == 0 else 0))
        image_label = Label(box, text="暂无图片", bg="#ffffff", fg="#68746e", width=34, height=12)
        image_label.pack(fill=BOTH, expand=True)
        info_label = Label(box, textvariable=info_var, bg="#f5f6f1", fg="#68746e", anchor="w", justify=LEFT)
        info_label.pack(fill=X, pady=(8, 0))
        return image_label, info_label

    def add_labeled_entry(self, parent: Frame, label: str, variable: StringVar, row: int, col: int) -> None:
        Label(parent, text=label, bg="#ffffff", fg="#15201c").grid(
            row=row,
            column=col,
            sticky="w",
            padx=(0 if col == 0 else 18, 8),
            pady=8,
        )
        Entry(parent, textvariable=variable, width=18).grid(row=row, column=col + 1, sticky="ew", pady=8)

    def enable_drag_and_drop(self) -> None:
        if DND_FILES is None:
            self.status.set("请选择图片。当前环境未启用拖拽库，exe 版本会包含拖拽支持。")
            return
        for widget in (self.root, self.file_list):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self.on_drop_files)

    def on_drop_files(self, event) -> None:
        paths = [Path(item) for item in self.root.tk.splitlist(event.data)]
        self.extend_files(expand_paths(paths))

    def add_files(self) -> None:
        paths = filedialog.askopenfilenames(
            title="选择图片",
            filetypes=(
                ("图片文件", "*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff"),
                ("所有文件", "*.*"),
            ),
        )
        self.extend_files(Path(path) for path in paths)

    def add_folder(self) -> None:
        folder = filedialog.askdirectory(title="选择图片文件夹")
        if not folder:
            return
        self.extend_files(expand_paths([Path(folder)]))

    def extend_files(self, paths) -> None:
        existing = {path.resolve() for path in self.files}
        added = 0
        for path in paths:
            path = Path(path)
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS or not path.exists():
                continue
            resolved = path.resolve()
            if resolved in existing:
                continue
            self.files.append(path)
            existing.add(resolved)
            self.file_list.insert(END, str(path))
            added += 1
        self.status.set(f"已添加 {added} 张图片，共 {len(self.files)} 张。")
        if added and not self.file_list.curselection():
            self.file_list.selection_set(0)
            self.show_file_preview(self.files[0])

    def clear_files(self) -> None:
        self.files.clear()
        self.results.clear()
        self.file_list.delete(0, END)
        self.clear_preview()
        self.status.set("列表已清空。")

    def choose_output_dir(self) -> None:
        folder = filedialog.askdirectory(title="选择保存位置")
        if folder:
            self.output_dir.set(folder)

    def on_select_file(self, _event=None) -> None:
        selection = self.file_list.curselection()
        if not selection:
            return
        self.show_file_preview(self.files[selection[0]])

    def show_file_preview(self, path: Path) -> None:
        try:
            image = Image.open(path)
            image = ImageOps.exif_transpose(image)
            self.original_photo = make_preview_photo(image)
            self.original_image_label.configure(image=self.original_photo, text="", bg="#ffffff")
            self.original_info.set(f"{path.name}\n{image.width} x {image.height}，{format_bytes(path.stat().st_size)}")
        except Exception as exc:
            self.original_image_label.configure(image="", text="原图无法预览")
            self.original_info.set(str(exc))

        result = self.results.get(path.resolve())
        if result and result.output_path.exists():
            self.show_compressed_preview(result)
        else:
            self.compressed_photo = None
            self.compressed_image_label.configure(image="", text="压缩后会显示在这里", bg="#ffffff")
            self.compressed_info.set("尚未压缩")

    def show_compressed_preview(self, result: CompressResult) -> None:
        image = Image.open(result.output_path)
        image = ImageOps.exif_transpose(image)
        self.compressed_photo = make_preview_photo(image)
        self.compressed_image_label.configure(image=self.compressed_photo, text="", bg="#ffffff")
        range_text = "已达到目标范围" if result.in_range else "已尽量接近目标范围"
        saved = 1 - result.output_size / result.original_size if result.original_size else 0
        self.compressed_info.set(
            f"{result.output_path.name}\n{result.width} x {result.height}，{format_bytes(result.output_size)}，"
            f"减少 {saved:.0%}\n{range_text}"
        )

    def clear_preview(self) -> None:
        self.original_photo = None
        self.compressed_photo = None
        self.original_image_label.configure(image="", text="暂无图片")
        self.compressed_image_label.configure(image="", text="压缩后会显示在这里")
        self.original_info.set("未选择图片")
        self.compressed_info.set("压缩后会显示在这里")

    def read_options(self) -> CompressOptions:
        try:
            min_kb = int(self.min_kb.get())
            max_kb = int(self.max_kb.get())
            max_side = int(self.max_side.get())
        except ValueError as exc:
            raise ValueError("压缩范围和最大边长必须填写数字。") from exc

        if min_kb <= 0 or max_kb <= 0 or min_kb > max_kb:
            raise ValueError("请输入有效范围，例如最小 150，最大 200。")
        if max_side < 200:
            raise ValueError("最大边长不能小于 200 px。")

        output_dir = Path(self.output_dir.get()).expanduser()
        return CompressOptions(
            min_bytes=min_kb * 1024,
            max_bytes=max_kb * 1024,
            max_side=max_side,
            output_format=self.output_format.get(),
            output_dir=output_dir,
            quality_mode=MODE_VALUES.get(self.quality_mode.get(), "balanced"),
        )

    def start_compress(self) -> None:
        if not self.files:
            messagebox.showinfo("提示", "请先添加图片。")
            return
        try:
            options = self.read_options()
        except ValueError as exc:
            messagebox.showerror("参数错误", str(exc))
            return

        self.compress_button.configure(state="disabled")
        thread = threading.Thread(target=self.compress_all, args=(options,), daemon=True)
        thread.start()

    def compress_all(self, options: CompressOptions) -> None:
        total = len(self.files)
        ok_count = 0

        for index, path in enumerate(self.files, start=1):
            self.root.after(0, self.status.set, f"正在处理 {index}/{total}: {path.name}")
            try:
                result = compress_image(path, options)
                self.results[path.resolve()] = result
                ok_count += 1
                self.root.after(0, self.refresh_selected_preview_if_needed, path)
                self.root.after(
                    0,
                    self.status.set,
                    f"完成 {index}/{total}: {result.output_path.name} ({result.output_size / 1024:.1f} KB)",
                )
            except Exception as exc:
                self.root.after(0, self.status.set, f"处理失败：{path.name}，{exc}")

        self.root.after(0, self.compress_button.configure, {"state": "normal"})
        self.root.after(0, messagebox.showinfo, "完成", f"压缩完成：成功 {ok_count} 张，保存到：\n{options.output_dir}")

    def refresh_selected_preview_if_needed(self, path: Path) -> None:
        selection = self.file_list.curselection()
        if selection and self.files[selection[0]].resolve() == path.resolve():
            self.show_file_preview(path)


def expand_paths(paths: list[Path]) -> list[Path]:
    expanded = []
    for path in paths:
        if path.is_dir():
            expanded.extend(child for child in path.rglob("*") if child.suffix.lower() in SUPPORTED_EXTENSIONS)
        else:
            expanded.append(path)
    return expanded


def make_preview_photo(image: Image.Image) -> ImageTk.PhotoImage:
    preview = image.copy()
    preview.thumbnail((320, 220), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(preview)


def compress_image(path: Path, options: CompressOptions) -> CompressResult:
    options.output_dir.mkdir(parents=True, exist_ok=True)
    original_size = path.stat().st_size

    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        img.thumbnail((options.max_side, options.max_side), Image.Resampling.LANCZOS)

        if options.output_format == "PNG":
            output_img = img.convert("RGBA") if "A" in img.getbands() else img.convert("RGB")
            blob = save_png(output_img)
            extension = ".png"
        else:
            output_img = prepare_lossy_image(img, options.output_format)
            blob = find_best_lossy_blob(output_img, options)
            extension = ".jpg" if options.output_format == "JPEG" else ".webp"

            for _ in range(8):
                if len(blob) <= target_max_bytes(options):
                    break
                scale = resize_scale(len(blob), options)
                new_size = (
                    max(1, round(output_img.width * scale)),
                    max(1, round(output_img.height * scale)),
                )
                if new_size == output_img.size:
                    break
                output_img = output_img.resize(new_size, Image.Resampling.LANCZOS)
                blob = find_best_lossy_blob(output_img, options)

        output_path = unique_output_path(options.output_dir, path.stem, extension)
        output_path.write_bytes(blob)
        return CompressResult(
            output_path=output_path,
            output_size=len(blob),
            original_size=original_size,
            width=output_img.width,
            height=output_img.height,
            in_range=options.min_bytes <= len(blob) <= options.max_bytes,
        )


def prepare_lossy_image(img: Image.Image, output_format: str) -> Image.Image:
    if output_format == "WEBP" and "A" in img.getbands():
        return img.convert("RGBA")

    background = Image.new("RGB", img.size, (255, 255, 255))
    if "A" in img.getbands():
        background.paste(img, mask=img.getchannel("A"))
        return background
    return img.convert("RGB")


def quality_bounds(options: CompressOptions) -> tuple[int, int]:
    if options.quality_mode == "clarity":
        return 45, 98
    if options.quality_mode == "small":
        return 5, 82
    if options.quality_mode == "strict":
        return 5, 96
    return 10, 94


def target_max_bytes(options: CompressOptions) -> int:
    if options.quality_mode == "small":
        return max(options.min_bytes, round(options.min_bytes + (options.max_bytes - options.min_bytes) * 0.15))
    return options.max_bytes


def resize_scale(current_size: int, options: CompressOptions) -> float:
    target = target_max_bytes(options)
    factor = 0.98 if options.quality_mode == "clarity" else 0.94
    return max(0.42, (target / current_size) ** 0.5 * factor)


def find_best_lossy_blob(img: Image.Image, options: CompressOptions) -> bytes:
    low, high = quality_bounds(options)
    max_bytes = target_max_bytes(options)
    in_range: tuple[bytes, int] | None = None
    largest_under: tuple[bytes, int] | None = None
    smallest_over: tuple[bytes, int] | None = None

    for _ in range(18):
        quality = (low + high) // 2
        blob = save_lossy(img, options.output_format, quality)
        size = len(blob)

        if size > max_bytes:
            if smallest_over is None or size < len(smallest_over[0]):
                smallest_over = (blob, quality)
            high = quality - 1
        else:
            if largest_under is None or size > len(largest_under[0]):
                largest_under = (blob, quality)
            if size >= options.min_bytes:
                in_range = (blob, quality)
            low = quality + 1

        if low > high:
            break

    if options.quality_mode == "strict":
        return (in_range or largest_under or smallest_over)[0]
    return (largest_under or in_range or smallest_over)[0]


def save_lossy(img: Image.Image, output_format: str, quality: int) -> bytes:
    buffer = BytesIO()
    save_kwargs = {"quality": quality, "optimize": True}
    if output_format == "JPEG":
        save_kwargs["progressive"] = True
    elif output_format == "WEBP":
        save_kwargs["method"] = 6
    img.save(buffer, format=output_format, **save_kwargs)
    return buffer.getvalue()


def save_png(img: Image.Image) -> bytes:
    buffer = BytesIO()
    img.save(buffer, format="PNG", optimize=True, compress_level=9)
    return buffer.getvalue()


def unique_output_path(folder: Path, stem: str, extension: str) -> Path:
    safe_stem = "".join(char if char not in r'\/:*?"<>|' else "_" for char in stem).strip() or "image"
    candidate = folder / f"{safe_stem}-compressed{extension}"
    counter = 2
    while candidate.exists():
        candidate = folder / f"{safe_stem}-compressed-{counter}{extension}"
        counter += 1
    return candidate


def format_bytes(size: int) -> str:
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.2f} MB"


def resource_path(filename: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / filename


def main() -> None:
    root = TkinterDnD.Tk() if TkinterDnD else __import__("tkinter").Tk()
    ImageCompressorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
