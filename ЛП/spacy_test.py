from difflib import SequenceMatcher
from generator import measure_time


import spacy



ratio = SequenceMatcher(None, "Д. Медведьев", "Дмитрий Медведьев").ratio()
print(ratio)
nlp = spacy.load("ru_core_news_lg")

@measure_time
def main(text):
    # 1. Load English model (run once in terminal before: python -m spacy download en_core_web_sm)
    # spacy.require_gpu() 
    
    # 2. Run the pipeline
    # doc = nlp(text)
    print(len(text))
    if len(text) > 10000:
        print(text)
    # 3. Print only person names
    # names = [ent.text for ent in doc.ents if ent.label_ == "PER"]
    # print(names)  # ['John Smith', 'Alice', 'Elon Musk']
    # print(doc.)

with open("./both.txt", "r", encoding="utf-8") as f:
    filename_list = f.readlines()
for fl in filename_list:
    with open(fl.replace("\n", ""), "r", encoding="utf-8") as ff:
        text = ff.read()
    main(text)