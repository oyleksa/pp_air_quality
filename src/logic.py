from utils import timer
from typing import Generator
import os 
import json
import sqlite3
from datetime import datetime, timedelta
import requests

class AirQualityAnalyzer:

    @staticmethod
    def load_settings(settings_path : str) -> dict:
        with open(settings_path, 'r', encoding="utf-8") as file:
            return json.load(file)

    def __init__(self, db_path : str, city : str, out_path : str, db_name : str, api_key : str, api_key_google_ai : str,
                 city_for_prediction : str, lat : float, lon : float):
        if not os.path.exists(db_path):
            raise FileNotFoundError(f"I can't find the file: {db_path}")
        
        self.db_path = db_path
        self.city = city
        self.out_path = out_path
        self.db_name = db_name
        self.api_key = api_key
        self.api_key_google_ai = api_key_google_ai
        self.city_for_prediction = city_for_prediction
        self.lat = lat
        self.lon = lon

        self._init_db()
        self.clear_db()

    def _init_db(self):
        with sqlite3.connect(self.db_name) as connection:
            cursor = connection.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS pollution_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    city TEXT,
                    timestamp TEXT,
                    average REAL,
                    max_val REAL,
                    station TEXT
                )
            ''')

            connection.commit()

    def save_to_db(self, data : dict):
        with sqlite3.connect(self.db_name) as connection:
            cursor = connection.cursor()
            query = ('''
                INSERT INTO pollution_logs (city, timestamp, average, max_val, station)
                           VALUES (?, ?, ?, ?, ?)
            ''')

            values = (
                self.city,
                data['Time'],
                data['Average'],
                data['Max'],
                data['Station']
            )

            cursor.execute(query, values)
            connection.commit()

    def clear_db(self):
        with sqlite3.connect(self.db_name) as connection:
            cursor = connection.cursor()
            cursor.execute('DELETE FROM pollution_logs')
            connection.commit()
        
    def min_max_pollution(self):
        with sqlite3.connect(self.db_name) as connection:
            connection.row_factory = sqlite3.Row
            cursor = connection.cursor()

            cursor.execute('''SELECT timestamp, average, max_val, station FROM pollution_logs
                        ORDER BY max_val DESC
                        LIMIT 1''')
            
            max_data = cursor.fetchone() 

            cursor.execute('''SELECT timestamp, average, max_val, station FROM pollution_logs
                           ORDER BY max_val ASC
                           LIMIT 1
                            ''')
            min_data = cursor.fetchone()

            print(f"\nPeak pollution detected on {max_data['timestamp']} at {max_data['station']}: {max_data['average']}.")
            print(f"The cleanest air recorded: {min_data['timestamp']} at {min_data['station']}: {min_data['average']}.") 
    
    def get_data_for_period_2023(self) -> float:
        today = datetime.now()
        today_in_2023 = today.replace(year=2023)
        week_ago_2023 = today_in_2023 - timedelta(days=6)

        compare_day = datetime(2023, 1, 7)

        if week_ago_2023 < compare_day:
            raise ValueError(f"In order to compare pollution from 2023 with real-time data, you need to run this program no earlier than 2023-01-07. Please try it later.")

        try: 
            with sqlite3.connect(self.db_name) as connection:
                connection.row_factory = sqlite3.Row
                cursor = connection.cursor()

                query = '''SELECT average FROM pollution_logs
                            WHERE timestamp BETWEEN ? AND ? 
                                '''
                
                week_ago_2023 = week_ago_2023.replace(hour=0, minute=0, second=0).strftime('%Y-%m-%dT%H:%M:%S')
                today_in_2023 = today_in_2023.replace(hour=0, minute=0, second=0).strftime('%Y-%m-%dT%H:%M:%S')
                
                cursor.execute(query, (week_ago_2023, today_in_2023))

                rows = cursor.fetchall()

                if not rows:
                    print("No data in this period.")
                    return 0.0
                
                selected_period = [row['average'] for row in rows]
                res = round((sum(selected_period) / len(selected_period)), 2)

                return res
            
        except sqlite3.Error as e:
            print(f"Something went wrong with the database {e}.")
            return 0.0
            
    def get_current_pollution_pm10(self) -> float:
        lat, lon = self.lat, self.lon
        api_key = self.api_key
        url = f'http://api.openweathermap.org/data/2.5/air_pollution?lat={lat}&lon={lon}&appid={api_key}'

        try: 
            response = requests.get(url)

            if response.status_code == 200:
                data = response.json()
                pm10_value = data['list'][0]['components']['pm10']
                return float(pm10_value)
            else:
                print(f"Error: {response.status_code}")
                return 0.0
            
        except requests.exceptions.RequestException:
            print("🚨 ERROR: it looks like you're having some issues with your internet connection (pollution in real-time data).")
            return 0.0
        
    def get_avg_pollution_in_rl(self) -> float:
        lat, lon = self.lat, self.lon
        api_key = self.api_key

        today_in_rl = datetime.now()
        week_ago_in_rl = today_in_rl - timedelta(days=6)

        start_unix = int(week_ago_in_rl.timestamp())
        end_unix = int(today_in_rl.timestamp())

        url = f"http://api.openweathermap.org/data/2.5/air_pollution/history?lat={lat}&lon={lon}&start={start_unix}&end={end_unix}&appid={api_key}"

        try: 
            response = requests.get(url)
            
            if response.status_code == 200:
                data = response.json()
                all_pm10 = [item['components']['pm10'] for item in data.get('list', [])]

                if all_pm10:
                    res = round((sum(all_pm10) / len(all_pm10)), 2)
                    return float(res)

                print("Error: no pollution data found in the response list.")
                return 0.0
            
        except requests.exceptions.RequestException:
            print("🚨 ERROR: it looks like you're having some issues with your internet connection.")
            return 0.0

    @timer
    def air_quality_generator(self, user_norm_input : float) -> Generator[dict, None, None]:

        try: 
            with open(self.db_path, 'r', encoding="utf-8") as file:
                with open(self.out_path, 'w', encoding="utf-8") as final_file:
                    header = next(file).strip().split(',')

                    city_indexes = [i for i, col in enumerate(header) if self.city in col]
                    city_headers = [header[i] for i in city_indexes] 

                    for line_num, line in enumerate(file, 2):
                        try: 
                            row = line.strip().split(",")
                            city_data = [row[i] for i in city_indexes]
                            clean_data = [float(x) for x in city_data if x and x.strip()]
                            
                            if clean_data:
                                avg_val = round(sum(clean_data) / len(clean_data), 2)
                                max_val = max(clean_data)
                                station = city_headers[clean_data.index(max_val)]

                                res_city_dict = {
                                        'Time' : row[0],
                                        'Max' : max_val,
                                        'Average' : avg_val,
                                        'Station' : station
                                    }
                                
                                self.save_to_db(res_city_dict)

                                if avg_val >= user_norm_input:

                                    report_line = f"Max: {max_val} at {res_city_dict['Station']} -> AVG: {avg_val}"
                                    final_file.write(f"{res_city_dict['Time']} - {report_line}\n")

                                    yield res_city_dict
                        
                        except Exception as e:
                            print(f"ERROR in the line {line_num} : {e}.")
                            continue

        except FileNotFoundError:
            print(f"ERROR: file not found {self.db_path}.")

    def generate_prediction(self):

        avg_in_period = self.get_data_for_period_2023()
        print("\n_____Avarage polution_____ ")
        print(avg_in_period)
        if not avg_in_period:
            print("Warning: No data found for this period!")