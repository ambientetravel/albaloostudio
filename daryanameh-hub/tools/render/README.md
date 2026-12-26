# Pictures made in-house

The porthole cabin, the ship from above, the ship at dusk, the iceberg, the river and the open
sea are 3D scenes, not photographs, and are credited on the site as «تصویرسازی سه‌بعدی: دریانامه».

They need the Blender Python module (`pip install bpy`). Each scene takes width, height, samples
and an output file:

    python tools/render/s_ice.py 1600 1200 56 ice.png

The result is then saved as WebP in `static/img/`.
