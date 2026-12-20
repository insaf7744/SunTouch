"""Оставляем только квадратную миниатюру, без исходного файла и EXIF."""

from io import BytesIO

from PIL import Image, ImageOps


def thumbnail(stream):
    try:
        with Image.open(stream, formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > 20000000:
                raise ValueError("Разрешение фотографии больше 20 Мп.")
            upright = ImageOps.exif_transpose(image)
            square = ImageOps.fit(upright.convert("RGB"), (240, 240), Image.Resampling.LANCZOS)
            result = BytesIO()
            square.save(result, "JPEG", quality=85)
            return result.getvalue()
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("Не удалось прочитать фото. Выберите JPEG, PNG или WebP.") from error
