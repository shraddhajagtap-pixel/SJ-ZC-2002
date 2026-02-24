import os
import re
import sys
import time
import numpy as np
import requests
import pandas as pd
import cloudscraper
from urllib.parse import quote, urljoin
from bs4 import BeautifulSoup
from curl_cffi import requests
from sqlalchemy import create_engine

main_url = "https://www.zaubacorp.com/"

db_202= create_engine("mysql://Shraddha:%s@192.168.0.202:3306/ZaubaCorp"% quote("Shraddha@2026"))
engine_116 = create_engine("mysql://shraddha:%s@192.168.0.116:3306/Shraddha_test" % quote("Efcdata@2025"))

headers = {

    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "accept-language": "en-US,en;q=0.9",
    "cache-control": "max-age=0",
    "priority": "u=0, i",
    "sec-ch-ua": '"Not(A:Brand";v="8", "Chromium";v="144", "Google Chrome";v="144"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "sec-fetch-dest": "document",
    "sec-fetch-mode": "navigate",
    "sec-fetch-site": "none",
    "sec-fetch-user": "?1",
    "upgrade-insecure-requests": "1",
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36",
}

def get_basic_info(soup):
    
    company_info_div = soup.find('div',id='company-information')
    table = company_info_div.find('table')


    data = {}
    for row in table.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) == 2:
            key = cells[0].get_text(strip=True)
            value = cells[1].get_text(" ", strip=True)
            data[key] = value

    return pd.DataFrame([data])

def get_director_info(soup): 

    director_div = soup.find('div',id='director-information-content')
    table = director_div.find('table')
    directors = []
    for row in table.find_all('tr'):
        cells = row.find_all("td")
        if len(cells) == 1 and "No current directors found" in cells[0].get_text(strip=True):
            directors.append({"message": cells[0].get_text(strip=True)})
        elif len(cells) == 4:
            directors.append({
                "DIN": cells[0].get_text(strip=True),
                "Director Name": cells[1].get_text(strip=True),
                "Designation": cells[2].get_text(strip=True),
                "Appointment Date": cells[3].get_text(strip=True),
            })

    return pd.DataFrame(directors)

def update_url(company_name,cin):

    updated_company_name = company_name.replace(' ','-').strip()
    updated_url = urljoin(main_url,updated_company_name + "-" + cin)

    return updated_url

def insert_data(df, table):
    flag = False
    try:
        with db_202.begin() as connection:
            df.to_sql(table, con = connection, if_exists='append', index=False)
            flag = True
    except Exception as e:
        print(f"Error while inserting data {e}")
    return flag

def main(df):

    for i,row in df.iterrows():

        try:
            company_name = row['Company']
            cin = row['Cin']

            print("processing : ",i)

            url = update_url(company_name,cin) 
            # Impersonate Chrome to bypass Cloudflare
            response = requests.get(
                url,
                impersonate="chrome",   # or "firefox"
                timeout=10,
                headers=headers
            )
            time.sleep(1)
            soup = BeautifulSoup(response.content,'html.parser')

            try:
                basic_df = get_basic_info(soup)
                basic_df['reference_id'] = cin
                try:
                    para_div = soup.find('p',id = 'about')
                    text = para_div.get_text(strip=True)
                    match = re.search(r"Registered address of .*? is (.*?)(?:Current status|$)", text)
                    if match:
                        address = match.group(1).strip()
                        print("Extracted Address:", address)
                except Exception as e:
                    print(e)
                    address = np.nan
                basic_df['Registered_Address'] = address
                     
                try:
                    previous_cins = []
                    header = soup.find("h3", string="Previous CINs")
                    if header:
                        parent_div = header.find_parent("div", class_="rc")
                        rows = parent_div.select("table tbody tr")

                        for row in rows:
                            cin = row.get_text(strip=True)
                            previous_cins.append(cin)

                    previous_cins = ', '.join(previous_cins) if isinstance(previous_cins, list) else previous_cins
                except Exception as e:
                    print(e)
                    previous_cins = np.nan
                basic_df['Previous_CINs'] = previous_cins  

                flag = insert_data(basic_df,'zc_company_details')
                print("company details ",flag)
            except Exception as e:
                print(e)

            try:
                directors_df = get_director_info(soup)
                directors_df['reference_id'] = cin

                flag = insert_data(directors_df,'zc_director_details')
                print("director details ",flag)
            except Exception as e:
                print(e)

            try:
                charges_div = soup.find('div',id = 'charges-content')
                table = pd.read_html(str(charges_div))
                charge_df = table[0]
                charge_df['reference_id'] = cin

                flag = insert_data(charge_df,'zc_charges_details')
                print("charges details ",flag)
            except Exception as e:
                print(e)

        except Exception as e:
            print(e)

if __name__== '__main__':

    # start = int(sys.argv[1])
    # end = int(sys.argv[2])

    start = 0
    end = 1452

    # sql = """select distinct t.Cin,t.Company  from ftbl.tbl_masterdata t where t.Company  in (select tm.Company from ftbl.tbl_masterdata tm where LENGTH(tm.Cin)=21 group by tm.Company having count(1)>1)"""
    # df = pd.read_sql(sql,con=engine_116)

    df = pd.read_excel('cin_company.xlsx')
    new_df = df.iloc[start:end]
    main(new_df)
