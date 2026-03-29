# https://www.kaggle.com/datasets/wisekinder/poland-air-quality-monitoring-dataset-2017-2023?resource=download - data set

from logic import AirQualityAnalyzer
from datetime import datetime
import json
import google.generativeai as genai

try: 
    config = AirQualityAnalyzer.load_settings("src/settings.json")

    analyzer = AirQualityAnalyzer(
        db_path=config["db_path"],
        city=config["city"],
        out_path=config["out_path"],
        db_name=config["db_name"],
        api_key=config["api_key"],
        api_key_google_ai=config["api_key_google_ai"],
        city_for_prediction=["city_for_prediction"],
        lat=config["lat"],
        lon=config["lon"]
    ) 

    while True:
        try:
            user_norm = float(input("Please, provide the desired environmental standards for comparison:"))
            break
        except Exception as e:
            print("ATTENTION! You need to enter a float number.")

    for process in analyzer.air_quality_generator(user_norm_input=user_norm):
        if process.get("Average", 0) >= user_norm:
            print(f"🚨 Alert: In {process['Station']} on {process['Time'][:10]}, the air pollution was really high {process['Average']}.")

    analyzer.min_max_pollution()
    
    raport_to_ai = {
        "City" : config["city_for_prediction"],
        "User-defined threshold" : user_norm,
        "Average pollution level in 2023 (in the same period)" : analyzer.get_data_for_period_2023(),
        "Current average pollution (last 7 days)" : analyzer.get_avg_pollution_in_rl(),
        "Raport date" : datetime.now().strftime("%Y-%m-%d %H:%M")
    }

    with open('outs/report.json', 'w', encoding="utf-8") as file:
        json.dump(raport_to_ai, file, indent=4)

    genai.configure(api_key=config["api_key_google_ai"])
    model = genai.GenerativeModel('gemini-2.5-flash')

    promt = f"""
            Act as an Environmental Data Analyst. Your task is to prepare a technical report, based on the following results:

            INPUT DATA (JSON):
            {raport_to_ai}

            ANALYTICAL CONTEXT & BIAS NOTICE:
            1. 2023 Baseline: Data was collected from monitoring stations in city centers (high urbanization, dense traffic, and industrial activity).
            2. 2026 Comparison: Data comes from new monitoring locations in less urbanized areas.
            3. Important: 2023 values are expected to be significantly higher due to station placement. Do not attribute the entire drop in emissions to new environmental rules alone.

            YOUR OBJECTIVE:
            Generate a professional, concise report in English that:
            - Compares average pollution levels between January 2023 and January 2026.
            - Critically evaluates whether the reduction is a result of the new environmental regulations or simply a change in geographical context.
            - Provides a "Reality Check" on whether the 2026 environmental targets are being met effectively.
            - Uses a technical, objective tone (avoid fluff).
            """
    try:
        response = model.generate_content(promt)
        analysis_ai = response.text

        with open('outs/final_analysis_report.md', 'w', encoding="utf-8") as file:
            file.write(analysis_ai)

        print("AI analyzed the data succesfully. Raport ready in outs/final_analysis_report.md.")

    except Exception as e:
        print(f"You have some issues with connection with AI: {e}")

except FileNotFoundError as e:
    print(f"You have a problem with file's path: {e}.")
except ValueError as e:
    print(f"You need to enter a float number. ERROR {e}")
except Exception as e:
    print(f"It's really bad, you need to check the code: {e}")