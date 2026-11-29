"""Reference list of Thailand's 77 provinces (76 provinces + Bangkok) grouped by region.

Uses the six-region geographic system, with Bangkok listed as its own region as the
project brief requests. Used for location search in English and Thai.
"""

PROVINCES: list[dict] = [
    # Bangkok
    {"en": "Bangkok", "th": "กรุงเทพมหานคร", "region": "Bangkok"},
    # Central (21)
    {"en": "Ang Thong", "th": "อ่างทอง", "region": "Central"},
    {"en": "Chai Nat", "th": "ชัยนาท", "region": "Central"},
    {"en": "Kamphaeng Phet", "th": "กำแพงเพชร", "region": "Central"},
    {"en": "Lopburi", "th": "ลพบุรี", "region": "Central"},
    {"en": "Nakhon Nayok", "th": "นครนายก", "region": "Central"},
    {"en": "Nakhon Pathom", "th": "นครปฐม", "region": "Central"},
    {"en": "Nakhon Sawan", "th": "นครสวรรค์", "region": "Central"},
    {"en": "Nonthaburi", "th": "นนทบุรี", "region": "Central"},
    {"en": "Pathum Thani", "th": "ปทุมธานี", "region": "Central"},
    {"en": "Phetchabun", "th": "เพชรบูรณ์", "region": "Central"},
    {"en": "Phichit", "th": "พิจิตร", "region": "Central"},
    {"en": "Phitsanulok", "th": "พิษณุโลก", "region": "Central"},
    {"en": "Phra Nakhon Si Ayutthaya", "th": "พระนครศรีอยุธยา", "region": "Central"},
    {"en": "Samut Prakan", "th": "สมุทรปราการ", "region": "Central"},
    {"en": "Samut Sakhon", "th": "สมุทรสาคร", "region": "Central"},
    {"en": "Samut Songkhram", "th": "สมุทรสงคราม", "region": "Central"},
    {"en": "Saraburi", "th": "สระบุรี", "region": "Central"},
    {"en": "Sing Buri", "th": "สิงห์บุรี", "region": "Central"},
    {"en": "Sukhothai", "th": "สุโขทัย", "region": "Central"},
    {"en": "Suphan Buri", "th": "สุพรรณบุรี", "region": "Central"},
    {"en": "Uthai Thani", "th": "อุทัยธานี", "region": "Central"},
    # Northern (9)
    {"en": "Chiang Mai", "th": "เชียงใหม่", "region": "Northern"},
    {"en": "Chiang Rai", "th": "เชียงราย", "region": "Northern"},
    {"en": "Lampang", "th": "ลำปาง", "region": "Northern"},
    {"en": "Lamphun", "th": "ลำพูน", "region": "Northern"},
    {"en": "Mae Hong Son", "th": "แม่ฮ่องสอน", "region": "Northern"},
    {"en": "Nan", "th": "น่าน", "region": "Northern"},
    {"en": "Phayao", "th": "พะเยา", "region": "Northern"},
    {"en": "Phrae", "th": "แพร่", "region": "Northern"},
    {"en": "Uttaradit", "th": "อุตรดิตถ์", "region": "Northern"},
    # Northeastern / Isan (20)
    {"en": "Amnat Charoen", "th": "อำนาจเจริญ", "region": "Northeastern"},
    {"en": "Bueng Kan", "th": "บึงกาฬ", "region": "Northeastern"},
    {"en": "Buriram", "th": "บุรีรัมย์", "region": "Northeastern"},
    {"en": "Chaiyaphum", "th": "ชัยภูมิ", "region": "Northeastern"},
    {"en": "Kalasin", "th": "กาฬสินธุ์", "region": "Northeastern"},
    {"en": "Khon Kaen", "th": "ขอนแก่น", "region": "Northeastern"},
    {"en": "Loei", "th": "เลย", "region": "Northeastern"},
    {"en": "Maha Sarakham", "th": "มหาสารคาม", "region": "Northeastern"},
    {"en": "Mukdahan", "th": "มุกดาหาร", "region": "Northeastern"},
    {"en": "Nakhon Phanom", "th": "นครพนม", "region": "Northeastern"},
    {"en": "Nakhon Ratchasima", "th": "นครราชสีมา", "region": "Northeastern"},
    {"en": "Nong Bua Lamphu", "th": "หนองบัวลำภู", "region": "Northeastern"},
    {"en": "Nong Khai", "th": "หนองคาย", "region": "Northeastern"},
    {"en": "Roi Et", "th": "ร้อยเอ็ด", "region": "Northeastern"},
    {"en": "Sakon Nakhon", "th": "สกลนคร", "region": "Northeastern"},
    {"en": "Sisaket", "th": "ศรีสะเกษ", "region": "Northeastern"},
    {"en": "Surin", "th": "สุรินทร์", "region": "Northeastern"},
    {"en": "Ubon Ratchathani", "th": "อุบลราชธานี", "region": "Northeastern"},
    {"en": "Udon Thani", "th": "อุดรธานี", "region": "Northeastern"},
    {"en": "Yasothon", "th": "ยโสธร", "region": "Northeastern"},
    # Eastern (7)
    {"en": "Chachoengsao", "th": "ฉะเชิงเทรา", "region": "Eastern"},
    {"en": "Chanthaburi", "th": "จันทบุรี", "region": "Eastern"},
    {"en": "Chonburi", "th": "ชลบุรี", "region": "Eastern"},
    {"en": "Prachinburi", "th": "ปราจีนบุรี", "region": "Eastern"},
    {"en": "Rayong", "th": "ระยอง", "region": "Eastern"},
    {"en": "Sa Kaeo", "th": "สระแก้ว", "region": "Eastern"},
    {"en": "Trat", "th": "ตราด", "region": "Eastern"},
    # Western (5)
    {"en": "Kanchanaburi", "th": "กาญจนบุรี", "region": "Western"},
    {"en": "Phetchaburi", "th": "เพชรบุรี", "region": "Western"},
    {"en": "Prachuap Khiri Khan", "th": "ประจวบคีรีขันธ์", "region": "Western"},
    {"en": "Ratchaburi", "th": "ราชบุรี", "region": "Western"},
    {"en": "Tak", "th": "ตาก", "region": "Western"},
    # Southern (14)
    {"en": "Chumphon", "th": "ชุมพร", "region": "Southern"},
    {"en": "Krabi", "th": "กระบี่", "region": "Southern"},
    {"en": "Nakhon Si Thammarat", "th": "นครศรีธรรมราช", "region": "Southern"},
    {"en": "Narathiwat", "th": "นราธิวาส", "region": "Southern"},
    {"en": "Pattani", "th": "ปัตตานี", "region": "Southern"},
    {"en": "Phang Nga", "th": "พังงา", "region": "Southern"},
    {"en": "Phatthalung", "th": "พัทลุง", "region": "Southern"},
    {"en": "Phuket", "th": "ภูเก็ต", "region": "Southern"},
    {"en": "Ranong", "th": "ระนอง", "region": "Southern"},
    {"en": "Satun", "th": "สตูล", "region": "Southern"},
    {"en": "Songkhla", "th": "สงขลา", "region": "Southern"},
    {"en": "Surat Thani", "th": "สุราษฎร์ธานี", "region": "Southern"},
    {"en": "Trang", "th": "ตรัง", "region": "Southern"},
    {"en": "Yala", "th": "ยะลา", "region": "Southern"},
]

_BY_NAME = {p["en"].lower(): p for p in PROVINCES} | {p["th"]: p for p in PROVINCES}


def find_province(name: str | None) -> dict | None:
    """Look up a province by English (case-insensitive) or Thai name."""
    if not name:
        return None
    return _BY_NAME.get(name.strip().lower()) or _BY_NAME.get(name.strip())


def region_for(province: str | None) -> str | None:
    p = find_province(province)
    return p["region"] if p else None
