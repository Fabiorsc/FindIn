
import tkinter as tk


class ProgressBarIndeterminada(tk.Canvas):
    def __init__(self, parent, text_alignment="center", background_color="#e5e5e5", block_color="#10ac1d"):
        super().__init__(parent, height=16, background=background_color, highlightthickness=0, bd=0)
        if text_alignment not in ("left", "center", "right"):
            raise ValueError("text_alignment deve ser 'left', 'center' ou 'right'.")
        self._text_alignment = text_alignment
        self._background_color = background_color
        self._block_color = block_color
        self._text = ""
        self._after_id = None
        self._interval = 10
        self._block_width = 80
        self._speed = 3
        self._position = -self._block_width
        self._fill_start = 0
        self._fill_end = 0
        self._regions = [tk.Canvas(self, highlightthickness=0, bd=0, takefocus=0) for _ in range(3)]

    def start(self, interval=10):
        self.stop()
        self._interval = interval
        self._position = -self._block_width
        self._animate()

    def stop(self):
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None
            self._fill_start = 0
            # self._fill_end = max(0, min(self._position + self._block_width, self.winfo_width()))
            self._fill_end = self.winfo_width()
            self._render_segments()

    def set_text(self, text):
        self._text = str(text)
        self._render_segments()

    def _contrast_text_color(self, color):
        rgb = self.winfo_rgb(color)
        channels = [component / 65535 for component in rgb]
        linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
        luminance = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
        contrast_black = (luminance + 0.05) / 0.05
        contrast_white = 1.05 / (luminance + 0.05)
        return "#000000" if contrast_black >= contrast_white else "#ffffff"

    def _render_segments(self):
        width = self.winfo_width()
        height = self.winfo_height()
        if width <= 1 or height <= 1:
            return

        start = max(0, min(self._fill_start, width))
        end = max(0, min(self._fill_end, width))
        boundaries = sorted(set([0, width, start, end]))
        text_color_background = self._contrast_text_color(self._background_color)
        text_color_block = self._contrast_text_color(self._block_color)

        if self._text_alignment == "left":
            text_x = 6
            anchor = "w"
        elif self._text_alignment == "right":
            text_x = width - 6
            anchor = "e"
        else:
            text_x = width / 2
            anchor = "center"

        region_index = 0
        for x1, x2 in zip(boundaries, boundaries[1:]):
            if x2 <= x1:
                continue

            is_block = start < end and x1 >= start and x2 <= end
            background = self._block_color if is_block else self._background_color
            foreground = text_color_block if is_block else text_color_background
            region = self._regions[region_index]
            region.configure(background=background)
            region.place(x=x1, y=0, width=x2 - x1, height=height)
            region.delete("all")

            if self._text:
                region.create_text(text_x - x1, height / 2, text=self._text, fill=foreground, anchor=anchor)

            region_index += 1

        for region in self._regions[region_index:]:
            region.place_forget()

    def _animate(self):
        width = self.winfo_width()
        if width > 1:
            self._position += self._speed
            if self._position > width:
                self._position = -self._block_width
            self._fill_start = self._position
            self._fill_end = self._position + self._block_width
            self._render_segments()

        self._after_id = self.after(self._interval, self._animate)

