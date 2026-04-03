import cloudscraper
import re
from bs4 import BeautifulSoup

def normalize_mrr(mrr_str):
    s = mrr_str.lower().replace('$', '').replace(',', '').strip()
    m = re.search(r'([\d\.]+)', s)
    return float(m.group(1)) if m else 0.0

def find_500():
    scraper = cloudscraper.create_scraper()
    for page in range(1, 20):
        print(f"Scanning page {page}...")
        r = scraper.get(f"https://trustmrr.com?page={page}")
        soup = BeautifulSoup(r.text, "html.parser")
        for link in soup.find_all('a', href=re.compile(r'^/startup/')):
            texts = list(link.stripped_strings)
            text = ' '.join(texts)
            money = re.findall(r'\$[\d,]+(?:\.\d+)?(?:[kmbKMB]+)?', text)
            if money:
                mrr = normalize_mrr(money[0])
                if 490 <= mrr <= 550:
                    print(f"FOUND MATCH: {texts[0]} -> {money[0]} ({link['href']})")
                    return

if __name__ == "__main__":
    find_500()
