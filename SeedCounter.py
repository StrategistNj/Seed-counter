import cv2
import numpy as np
import os
import webbrowser
from tkinterdnd2 import DND_FILES, TkinterDnD
from tkinter import Tk, Label, messagebox, BOTH, YES, Canvas, Frame
from PIL import Image, ImageTk, ImageOps



def count_seeds(image_path, output_path):
    image = cv2.imread(image_path)
    if image is None:
        raise FileNotFoundError("Image not found or invalid.")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 50, 255, cv2.THRESH_BINARY_INV)
    kernel = np.ones((3, 3), np.uint8)
    opening = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=2)
    sure_bg = cv2.dilate(opening, kernel, iterations=3)
    dist_transform = cv2.distanceTransform(opening, cv2.DIST_L2, 5)
    _, sure_fg = cv2.threshold(dist_transform, 0.5 * dist_transform.max(), 255, 0)
    sure_fg = np.uint8(sure_fg)
    unknown = cv2.subtract(sure_bg, sure_fg)
    _, markers = cv2.connectedComponents(sure_fg)
    markers = markers + 1
    markers[unknown == 255] = 0
    markers = cv2.watershed(image, markers)
    image[markers == -1] = [255, 0, 0]

    count = 0
    for marker in range(2, markers.max() + 1):
        mask = np.uint8(markers == marker)
        M = cv2.moments(mask)
        if M["m00"] != 0:
            cX = int(M["m10"] / M["m00"])
            cY = int(M["m01"] / M["m00"])
            count += 1
            cv2.circle(image, (cX, cY), 5, (0, 0, 255), -1)
            cv2.putText(image, str(count), (cX + 5, cY - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

    cv2.imwrite(output_path, image)
    return count, image


# ---------------------------------------------------

class SeedCounterApp(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title("seed counter")
        self.geometry("800x600")

        # Initial prompt information
        self.label_info = Label(self, text="Drag the picture file into this window", font=("Arial", 16))
        self.label_info.pack(pady=20)

        # A label used to display the counting results
        self.count_label = Label(self, text="", font=("Arial", 20, "bold"), fg="blue")
        self.count_label.pack(pady=10)

        # A Canvas used for displaying processed images
        self.image_canvas = Canvas(self, bg=self.cget('bg'))
        self.image_canvas.pack(pady=10, fill=BOTH, expand=YES)

        # Define a variable to store the original PIL image object for scaling
        self.original_image_pil = None
        self.zoom_scale = 1.0
        self.image_id = None

        # Drag the relevant variables
        self.last_x, self.last_y = 0, 0
        self.x_offset, self.y_offset = 0, 0

        # Set the entire window as a drag-and-drop target
        self.drop_target_register(DND_FILES)
        self.dnd_bind('<<Drop>>', self.drop_event)

        # Bind the mouse event to the Canvas
        self.image_canvas.bind("<MouseWheel>", self.zoom_image)
        self.image_canvas.bind("<Button-1>", self.on_button_press)
        self.image_canvas.bind("<B1-Motion>", self.on_move_drag)


        self.footer_label = Label(
            self,
            text="@StrategistNj",
            font=("Arial", 10, "italic"),
            fg="gray"
        )
        self.footer_label.pack(side="bottom", pady=5)

        # ------------------------------------

    def drop_event(self, event):
        file_path = self.tk.splitlist(event.data)[0]

        if not file_path.lower().endswith(('.jpg', '.jpeg', '.png')):
            messagebox.showwarning("Error", "Please drag a valid image file.")
            return

        try:
            output_dir = os.path.join(os.path.dirname(file_path), "results")
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(output_dir, os.path.basename(file_path) + "_result.jpg")

            count, processed_image_cv = count_seeds(file_path, output_path)

            self.original_image_pil = Image.fromarray(cv2.cvtColor(processed_image_cv, cv2.COLOR_BGR2RGB))
            self.zoom_scale = 1.0
            self.x_offset, self.y_offset = 0, 0

            self.update_image_display()

            self.label_info.config(text=f"The result has been saved to: {output_path}"
                                        f"\nRemember to check the missing seed!")
            self.count_label.config(text=f"Seed number: {count}")

        except Exception as e:
            messagebox.showerror("error", f"An error occurred while processing the picture: {e}")

    def update_image_display(self):
        if self.original_image_pil:
            self.image_canvas.delete("all")

            width, height = self.original_image_pil.size
            new_width = int(width * self.zoom_scale)
            new_height = int(height * self.zoom_scale)

            resized_image = self.original_image_pil.resize((new_width, new_height), Image.Resampling.LANCZOS)
            self.tk_image = ImageTk.PhotoImage(resized_image)

            canvas_width = self.image_canvas.winfo_width()
            canvas_height = self.image_canvas.winfo_height()

            image_x = (canvas_width - new_width) / 2 + self.x_offset
            image_y = (canvas_height - new_height) / 2 + self.y_offset

            self.image_id = self.image_canvas.create_image(image_x, image_y, image=self.tk_image, anchor="nw")
            self.image_canvas.image = self.tk_image

    def zoom_image(self, event):
        if self.original_image_pil:
            if event.delta > 0:
                self.zoom_scale *= 1.1
            else:
                self.zoom_scale /= 1.1

            if self.zoom_scale > 5.0: self.zoom_scale = 5.0
            if self.zoom_scale < 0.1: self.zoom_scale = 0.1

            if self.zoom_scale <= 1.05 and self.zoom_scale >= 0.95:
                self.x_offset = 0
                self.y_offset = 0

            self.update_image_display()

    def on_button_press(self, event):
        self.last_x, self.last_y = event.x, event.y

    def on_move_drag(self, event):
        if self.original_image_pil:
            dx = event.x - self.last_x
            dy = event.y - self.last_y

            self.x_offset += dx
            self.y_offset += dy

            self.last_x, self.last_y = event.x, event.y

            self.image_canvas.move(self.image_id, dx, dy)




if __name__ == "__main__":
    app = SeedCounterApp()
    app.mainloop()