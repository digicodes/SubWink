SubWink · External components / Dış bileşenler

Bu arşiv Windows başlatıcısının kaynaklarını ve uygulamanın Python kaynaklarını içerir. Üçüncü taraf Python paketleri, Qt kitaplıkları, OCR ve çeviri modelleri kurulum sırasında veya ilk kullanımda ayrıca edinilir. Bunların lisansları kendi dosyalarında yer alır. İnternet gerekebilir. Bir dil çifti kurulmadan o çift için çevrimdışı çeviri beklenmemelidir.

External Python packages and models are installed separately. Their individual terms apply. See requirements.txt, windows-ocr.txt and pyproject.toml for direct requirements. Inspect installed package metadata and license files under app/.venv/Lib/site-packages for exact versions, transitive dependencies and terms.

Desktop and capture
PySide6 / Qt for Python · https://doc.qt.io/qtforpython-6/
mss · https://pypi.org/project/mss/
Pillow · https://pypi.org/project/Pillow/
NumPy · https://pypi.org/project/numpy/
OpenCV · https://pypi.org/project/opencv-python/
WinRT projections (optional) · https://github.com/pywinrt/pywinrt

Recognition and translation
RapidOCR · https://pypi.org/project/rapidocr-onnxruntime/
ONNX Runtime · https://pypi.org/project/onnxruntime/
Argos Translate · https://github.com/argosopentech/argos-translate
CTranslate2 · https://pypi.org/project/ctranslate2/
langdetect · https://pypi.org/project/langdetect/
Language packages · https://github.com/argosopentech/argospm-index

Before redistributing a bundled installation, check the actual licenses of each wheel, native library and model. Do not assume that engine terms cover weights. The source ZIP does not include a Python runtime or cached models.
Requests · https://requests.readthedocs.io/
