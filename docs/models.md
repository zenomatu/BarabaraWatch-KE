# Model & Tool Citations

<!-- Auto-generated from models/registry.yaml by scripts/generate_docs.py -->

BarabaraWatch-KE stands on the shoulders of open-source AI researchers and engineers. Every integrated model, visualization tool, and architectural inspiration is credited below to its original creators.

| Model / Tool | Original Author(s) | GitHub Repository | License | Role in BarabaraWatch-KE |
|---|---|---|---|---|
| **Netron** | Lutz Roeder | [lutzroeder/netron](https://github.com/lutzroeder/netron) | `MIT` | Interactive neural network architecture visualizer used to inspect exported ONNX/PyTorch road-safety models. |
| **Recognize Anything (RAM / RAM++)** | Xinyu Huang, Yi-Jie Huang, Youcai Zhang, Weiwei Tian, Rui Feng, Yuejie Zhang, Yanchun Xie, Yaqian Li, and Lei Zhang | [xinyu1205/recognize-anything](https://github.com/xinyu1205/recognize-anything) | `Apache-2.0` | Foundation open-vocabulary image tagging model for enriching violation keyframes with road context tags. |
| **InterpretML** | Harsha Nori, Samuel Jenkins, Paul Koch, and Rich Caruana (Microsoft InterpretML) | [interpretml/interpret](https://github.com/interpretml/interpret) | `MIT` | Glass-box Explainable Boosting Machine (EBM) and interpretability framework for transparent violation severity & hotspot risk scoring. |
| **Keystone** | Colin Armstrong | [seeARMS/keystone](https://github.com/seeARMS/keystone) | `Apache-2.0` | Open-source local camera AI architecture inspiring BarabaraWatch-KE's ONNX local inference, plain-English event search, and modular LPR roadmap. |
| **Ultralytics YOLO (YOLOv8 / YOLO11)** | Glenn Jocher, Jing Qiu, and Ayush Chaurasia (Ultralytics) | [ultralytics/ultralytics](https://github.com/ultralytics/ultralytics) | `AGPL-3.0` | Real-time multi-class bounding-box detector for cars, buses/matatus, trucks, motorcycles/boda bodas, and pedestrians. |
| **ByteTrack** | Yifu Zhang, Peize Sun, Yi Jiang, Dongdong Yu, Fucheng Weng, Zehuan Yuan, Ping Luo, Wenyu Liu, and Xinggang Wang | [ifzhang/ByteTrack](https://github.com/ifzhang/ByteTrack) | `MIT` | High-accuracy multi-object tracking algorithm associating bounding boxes across frames to compute vehicle motion vectors. |

## Detailed Attributions & Academic References

### Netron (`@lutzroeder`)
- **Repository:** https://github.com/lutzroeder/netron
- **Author(s):** Lutz Roeder
- **License:** `MIT`
- **Integration Status:** Integrated (CLI helper: barabara inspect)
- **How Used Here:** Used locally to inspect exported ONNX vehicle detection and OCR model graphs for learning, debugging input/output tensors, and verifying lightweight edge deployment.
- **Citation:** Roeder, L. (2017). Netron, Visualizer for neural network, deep learning, and machine learning models [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.6842904

```bibtex
@software{roeder_netron,
  author       = {Roeder, Lutz},
  title        = {Netron: Visualizer for neural network, deep learning and machine learning models},
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.6842904},
  url          = {https://github.com/lutzroeder/netron}
}
```

### Recognize Anything (RAM / RAM++) (`@xinyu1205`)
- **Repository:** https://github.com/xinyu1205/recognize-anything
- **Author(s):** Xinyu Huang, Yi-Jie Huang, Youcai Zhang, Weiwei Tian, Rui Feng, Yuejie Zhang, Yanchun Xie, Yaqian Li, and Lei Zhang
- **License:** `Apache-2.0`
- **Integration Status:** Integrated (Optional Plugin Adapter: barabarawatch.models.ram_tagger)
- **How Used Here:** Optional keyframe tagger that enriches flagged violation clips with semantic scene attributes (e.g., bus, motorcycle, pedestrian, pavement, smoke, helmet, night) to support plain-English search and future offence discovery.
- **Citation:** Huang, X., Huang, Y.-J., Zhang, Y., Tian, W., Feng, R., Zhang, Y., Xie, Y., Li, Y., & Zhang, L. (2023). Open-Set Image Tagging with Multi-Grained Text Supervision. arXiv:2310.15200.

```bibtex
@article{huang2023open,
  title   = {Open-Set Image Tagging with Multi-Grained Text Supervision},
  author  = {Huang, Xinyu and Huang, Yi-Jie and Zhang, Youcai and Tian, Weiwei and Feng, Rui and Zhang, Yuejie and Xie, Yanchun and Li, Yaqian and Zhang, Lei},
  journal = {arXiv preprint arXiv:2310.15200},
  year    = {2023},
  url     = {https://github.com/xinyu1205/recognize-anything}
}
```

### InterpretML (`@interpretml`)
- **Repository:** https://github.com/interpretml/interpret
- **Author(s):** Harsha Nori, Samuel Jenkins, Paul Koch, and Rich Caruana (Microsoft InterpretML)
- **License:** `MIT`
- **Integration Status:** Integrated (Glass-Box Risk Scorer + EBM Trainer: barabarawatch.scoring.explainer)
- **How Used Here:** Provides transparent, per-feature additive explanations showing exactly why a traffic violation or road segment received a HIGH/CRITICAL risk score, with a pluggable ExplainableBoostingClassifier trainer once labeled Kenyan incident logs grow.
- **Citation:** Nori, H., Jenkins, S., Koch, P., & Caruana, R. (2019). InterpretML: A Unified Framework for Machine Learning Interpretability. arXiv:1909.09223.

```bibtex
@article{nori2019interpretml,
  title   = {InterpretML: A Unified Framework for Machine Learning Interpretability},
  author  = {Nori, Harsha and Jenkins, Samuel and Koch, Paul and Caruana, Rich},
  journal = {arXiv preprint arXiv:1909.09223},
  year    = {2019},
  url     = {https://github.com/interpretml/interpret}
}
```

### Keystone (`@seeARMS`)
- **Repository:** https://github.com/seeARMS/keystone
- **Author(s):** Colin Armstrong
- **License:** `Apache-2.0`
- **Integration Status:** Architectural Reference & Search Pattern Integrated (barabarawatch.storage.search)
- **How Used Here:** Inspires our local-first privacy architecture, SHA-256 verified ONNX model pattern, SQLite plain-English event search over scene descriptions and tags, and planned Phase 2 Apache-2.0/MIT LPR pipeline (YOLOX + fast-plate-ocr).
- **Citation:** Armstrong, C. (2025). Keystone: Open-source virtual AI Key and AI Port with local models [Computer software]. GitHub. https://github.com/seeARMS/keystone

```bibtex
@software{armstrong_keystone,
  author    = {Armstrong, Colin},
  title     = {Keystone: Local AI Video Search, Event Descriptions, and Camera Detections},
  publisher = {GitHub},
  url       = {https://github.com/seeARMS/keystone}
}
```

### Ultralytics YOLO (YOLOv8 / YOLO11) (`@ultralytics`)
- **Repository:** https://github.com/ultralytics/ultralytics
- **Author(s):** Glenn Jocher, Jing Qiu, and Ayush Chaurasia (Ultralytics)
- **License:** `AGPL-3.0`
- **Integration Status:** Integrated (Optional Plugin Detector: barabarawatch.models.yolo_detector)
- **How Used Here:** Recommended Phase 1 bounding-box detector to localize vehicles frame-by-frame for wrong-lane trajectory analysis, and supports one-command ONNX export for visual inspection in Netron. Note: AGPL-3.0 applies when using Ultralytics weights/runtime.
- **Citation:** Jocher, G., Qiu, J., & Chaurasia, A. (2023). Ultralytics YOLO [Computer software]. https://github.com/ultralytics/ultralytics

```bibtex
@software{jocher_ultralytics_yolo,
  author    = {Jocher, Glenn and Qiu, Jing and Chaurasia, Ayush},
  title     = {Ultralytics YOLO},
  publisher = {GitHub},
  url       = {https://github.com/ultralytics/ultralytics}
}
```

### ByteTrack (`@ifzhang`)
- **Repository:** https://github.com/ifzhang/ByteTrack
- **Author(s):** Yifu Zhang, Peize Sun, Yi Jiang, Dongdong Yu, Fucheng Weng, Zehuan Yuan, Ping Luo, Wenyu Liu, and Xinggang Wang
- **License:** `MIT`
- **Integration Status:** Integrated (IoU/ByteTrack-style tracking via Ultralytics or built-in lightweight IoU tracker)
- **How Used Here:** Maintains persistent vehicle Track IDs across consecutive video frames so the wrong-lane rule engine can compute smoothed heading vectors and prevent duplicate alerts for the same vehicle.
- **Citation:** Zhang, Y., Sun, P., Jiang, Y., Yu, D., Weng, F., Yuan, Z., Luo, P., Liu, W., & Wang, X. (2022). ByteTrack: Multi-Object Tracking by Associating Every Detection Box. ECCV 2022.

```bibtex
@inproceedings{zhang2022bytetrack,
  title     = {ByteTrack: Multi-Object Tracking by Associating Every Detection Box},
  author    = {Zhang, Yifu and Sun, Peize and Jiang, Yi and Yu, Dongdong and Weng, Fucheng and Yuan, Zehuan and Luo, Ping and Liu, Wenyu and Wang, Xinggang},
  booktitle = {European Conference on Computer Vision (ECCV)},
  year      = {2022},
  url       = {https://github.com/ifzhang/ByteTrack}
}
```
