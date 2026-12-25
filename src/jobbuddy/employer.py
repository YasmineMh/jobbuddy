"""Who posted the advert: the end employer, an IT-services / consulting firm, or a recruiter.

LinkedIn's own industry field is the strongest signal and wins when present; the advert's
wording is next; the company name is only a hint. Advert evidence can still move a "direct"
industry to consultancy (an "onsite technical anchor, working directly with client business"
posted under a Transportation industry).
"""
from .lexicon import workplace as wx

KINDS = ("direct", "consultancy", "recruiter", "unknown")
LABEL = {"direct": "Direct employer", "consultancy": "IT services / consulting",
         "recruiter": "Recruiter / agency", "unknown": "Unknown"}
RANK = {"unknown": 0, "direct": 1, "consultancy": 2, "recruiter": 3}


def kind_of(company, desc, industry="") -> tuple:
    """Returns (kind, why)."""
    company, desc, industry = company or "", desc or "", industry or ""
    if industry and wx.INDUSTRY_RECRUITER.search(industry):
        return "recruiter", f"industry: {industry}"
    if industry and wx.INDUSTRY_CONSULTANCY.search(industry):
        if wx.PRODUCT_BODY.search(desc) and not wx.CONSULTANCY_BODY.search(desc) \
                and not wx.RECRUITER_BODY.search(desc):
            return "direct", "product-ownership wording outweighs a self-declared IT-services industry"
        return "consultancy", f"industry: {industry}"
    for kind, rx in (("recruiter", wx.RECRUITER_BODY), ("consultancy", wx.CONSULTANCY_BODY)):
        m = rx.search(desc)
        if m:
            return kind, m.group(0)
    if wx.RECRUITER_NAME.search(company):
        return "recruiter", "company name"
    if wx.CONSULTANCY_NAME.search(company):
        return "consultancy", "company name"
    if not desc and not industry:
        return "unknown", ""
    return "direct", ""
