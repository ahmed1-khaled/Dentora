"""Constants shared by preprocessing and inference (deployment copy).

Must stay identical to the training project's config: class ids/names are also stored in
the weights and model_card.json, and are checked at load time.
"""
CLASS_NAMES = {0: "Caries", 1: "Lesion_Periapical", 2: "Restoration"}
CLASS_COLORS = {0: (230, 57, 70), 1: (255, 183, 3), 2: (69, 123, 157)}  # RGB, for render()
NMS_IOU = 0.7  # identical to validation / test evaluation
