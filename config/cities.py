# ─────────────────────────────────────────────────────────────────────────────
# MAICRAS-India  |  config/cities.py
# Top-20 polluted cities configuration — air + water metadata
# ─────────────────────────────────────────────────────────────────────────────

CITIES = {
    "Byrnihat": {
        "state": "Assam",
        "lat": 26.02,
        "lon": 91.88,
        "cpcb_station_id": "site_31",
        "river": "Umiam",
        "river_basin": "Brahmaputra",
        "cpcb_water_station": "BR-1",
        "primary_air_source": "industrial",
        "primary_water_source": "industrial_effluent",
        "ncap_city": False,
        "population": 20000,
    },
    "Delhi": {
        "state": "Delhi",
        "lat": 28.61,
        "lon": 77.21,
        "cpcb_station_id": "site_204",
        "river": "Yamuna",
        "river_basin": "Yamuna",
        "cpcb_water_station": "YA-10",
        "primary_air_source": "vehicles_industry",
        "primary_water_source": "untreated_sewage",
        "ncap_city": True,
        "population": 32900000,
    },
    "Faridabad": {
        "state": "Haryana",
        "lat": 28.41,
        "lon": 77.31,
        "cpcb_station_id": "site_116",
        "river": "Yamuna",
        "river_basin": "Yamuna",
        "cpcb_water_station": "YA-12",
        "primary_air_source": "industry_vehicles",
        "primary_water_source": "industrial_effluent",
        "ncap_city": True,
        "population": 1800000,
    },
    "Loni": {
        "state": "Uttar Pradesh",
        "lat": 28.75,
        "lon": 77.28,
        "cpcb_station_id": "site_217",
        "river": "Hindon",
        "river_basin": "Yamuna",
        "cpcb_water_station": "HN-3",
        "primary_air_source": "brick_kilns_waste",
        "primary_water_source": "industrial_effluent",
        "ncap_city": False,
        "population": 600000,
    },
    "Gurugram": {
        "state": "Haryana",
        "lat": 28.46,
        "lon": 77.03,
        "cpcb_station_id": "site_115",
        "river": "Yamuna",
        "river_basin": "Yamuna",
        "cpcb_water_station": "YA-11",
        "primary_air_source": "vehicles_construction",
        "primary_water_source": "industrial_sewage",
        "ncap_city": True,
        "population": 1500000,
    },
    "Noida": {
        "state": "Uttar Pradesh",
        "lat": 28.54,
        "lon": 77.39,
        "cpcb_station_id": "site_214",
        "river": "Yamuna",
        "river_basin": "Yamuna",
        "cpcb_water_station": "YA-14",
        "primary_air_source": "vehicles_construction",
        "primary_water_source": "industrial_sewage",
        "ncap_city": True,
        "population": 900000,
    },
    "Greater Noida": {
        "state": "Uttar Pradesh",
        "lat": 28.47,
        "lon": 77.50,
        "cpcb_station_id": "site_215",
        "river": "Hindon",
        "river_basin": "Yamuna",
        "cpcb_water_station": "HN-4",
        "primary_air_source": "industry_dust",
        "primary_water_source": "industrial_effluent",
        "ncap_city": False,
        "population": 700000,
    },
    "Ghaziabad": {
        "state": "Uttar Pradesh",
        "lat": 28.67,
        "lon": 77.43,
        "cpcb_station_id": "site_216",
        "river": "Hindon",
        "river_basin": "Yamuna",
        "cpcb_water_station": "HN-2",
        "primary_air_source": "manufacturing_vehicles",
        "primary_water_source": "industrial_effluent",
        "ncap_city": True,
        "population": 1700000,
    },
    "Muzaffarnagar": {
        "state": "Uttar Pradesh",
        "lat": 29.47,
        "lon": 77.70,
        "cpcb_station_id": "site_218",
        "river": "Kali Nadi",
        "river_basin": "Ganga",
        "cpcb_water_station": "KN-1",
        "primary_air_source": "crop_burning_industry",
        "primary_water_source": "sugar_mill_effluent",
        "ncap_city": False,
        "population": 500000,
    },
    "Bhiwadi": {
        "state": "Rajasthan",
        "lat": 28.21,
        "lon": 76.86,
        "cpcb_station_id": "site_178",
        "river": "Sahibi",
        "river_basin": "Yamuna",
        "cpcb_water_station": "SB-1",
        "primary_air_source": "industrial_zone",
        "primary_water_source": "industrial_groundwater",
        "ncap_city": False,
        "population": 230000,
    },
    "Sri Ganganagar": {
        "state": "Rajasthan",
        "lat": 29.92,
        "lon": 73.88,
        "cpcb_station_id": "site_182",
        "river": "Ghaggar",
        "river_basin": "Ghaggar-Hakra",
        "cpcb_water_station": "GG-1",
        "primary_air_source": "stubble_desert_dust",
        "primary_water_source": "agricultural_runoff",
        "ncap_city": False,
        "population": 340000,
    },
    "Hanumangarh": {
        "state": "Rajasthan",
        "lat": 29.58,
        "lon": 74.33,
        "cpcb_station_id": "site_183",
        "river": "Ghaggar",
        "river_basin": "Ghaggar-Hakra",
        "cpcb_water_station": "GG-2",
        "primary_air_source": "stubble_dust",
        "primary_water_source": "agricultural_runoff",
        "ncap_city": False,
        "population": 200000,
    },
    "Mullanpur": {
        "state": "Punjab",
        "lat": 30.73,
        "lon": 76.65,
        "cpcb_station_id": "site_162",
        "river": "Beas",
        "river_basin": "Sutlej",
        "cpcb_water_station": "BE-2",
        "primary_air_source": "stubble_burning",
        "primary_water_source": "agricultural_runoff",
        "ncap_city": False,
        "population": 80000,
    },
    "Patna": {
        "state": "Bihar",
        "lat": 25.59,
        "lon": 85.13,
        "cpcb_station_id": "site_51",
        "river": "Ganga",
        "river_basin": "Ganga",
        "cpcb_water_station": "GA-22",
        "primary_air_source": "vehicles_biomass",
        "primary_water_source": "sewage_arsenic",
        "ncap_city": True,
        "population": 2100000,
    },
    "Mandi Gobindgarh": {
        "state": "Punjab",
        "lat": 30.67,
        "lon": 76.32,
        "cpcb_station_id": "site_163",
        "river": "Sutlej",
        "river_basin": "Sutlej",
        "cpcb_water_station": "SJ-5",
        "primary_air_source": "steel_industry",
        "primary_water_source": "steel_effluent",
        "ncap_city": False,
        "population": 120000,
    },
    "Muzaffarpur": {
        "state": "Bihar",
        "lat": 26.12,
        "lon": 85.39,
        "cpcb_station_id": "site_52",
        "river": "Gandak",
        "river_basin": "Ganga",
        "cpcb_water_station": "GD-1",
        "primary_air_source": "biomass_construction",
        "primary_water_source": "sewage_biomass",
        "ncap_city": False,
        "population": 400000,
    },
    "Ballabgarh": {
        "state": "Haryana",
        "lat": 28.34,
        "lon": 77.32,
        "cpcb_station_id": "site_117",
        "river": "Yamuna",
        "river_basin": "Yamuna",
        "cpcb_water_station": "YA-13",
        "primary_air_source": "industrial_belt",
        "primary_water_source": "industrial_effluent",
        "ncap_city": False,
        "population": 250000,
    },
    "Agra": {
        "state": "Uttar Pradesh",
        "lat": 27.18,
        "lon": 78.01,
        "cpcb_station_id": "site_219",
        "river": "Yamuna",
        "river_basin": "Yamuna",
        "cpcb_water_station": "YA-20",
        "primary_air_source": "foundries_vehicles",
        "primary_water_source": "foundry_sewage",
        "ncap_city": True,
        "population": 1600000,
    },
    "Kanpur": {
        "state": "Uttar Pradesh",
        "lat": 26.46,
        "lon": 80.32,
        "cpcb_station_id": "site_220",
        "river": "Ganga",
        "river_basin": "Ganga",
        "cpcb_water_station": "GA-15",
        "primary_air_source": "tanneries_industry",
        "primary_water_source": "tannery_chromium",
        "ncap_city": True,
        "population": 3100000,
    },
    "Sonipat": {
        "state": "Haryana",
        "lat": 28.99,
        "lon": 77.01,
        "cpcb_station_id": "site_118",
        "river": "Yamuna",
        "river_basin": "Yamuna",
        "cpcb_water_station": "YA-8",
        "primary_air_source": "rapid_urbanisation",
        "primary_water_source": "industrial_effluent",
        "ncap_city": False,
        "population": 450000,
    },
}

# Extend coverage to major cities across all Indian states (baseline-ready defaults).
ADDITIONAL_MAJOR_CITIES = {
    "Visakhapatnam": {"state": "Andhra Pradesh", "lat": 17.6868, "lon": 83.2185, "river": "Gosthani", "river_basin": "East Coast", "primary_air_source": "industry_port_transport", "primary_water_source": "industrial_effluent", "population": 2100000},
    "Itanagar": {"state": "Arunachal Pradesh", "lat": 27.0844, "lon": 93.6053, "river": "Dikrong", "river_basin": "Brahmaputra", "primary_air_source": "transport_dust", "primary_water_source": "sewage_runoff", "population": 60000},
    "Dispur": {"state": "Assam", "lat": 26.1400, "lon": 91.7900, "river": "Bharalu", "river_basin": "Brahmaputra", "primary_air_source": "transport", "primary_water_source": "sewage_runoff", "population": 250000},
    "Raipur": {"state": "Chhattisgarh", "lat": 21.2514, "lon": 81.6296, "river": "Kharun", "river_basin": "Mahanadi", "primary_air_source": "industry_transport", "primary_water_source": "industrial_effluent", "population": 1900000},
    "Panaji": {"state": "Goa", "lat": 15.4909, "lon": 73.8278, "river": "Mandovi", "river_basin": "West Coast", "primary_air_source": "transport_tourism", "primary_water_source": "sewage_runoff", "population": 120000},
    "Ahmedabad": {"state": "Gujarat", "lat": 23.0225, "lon": 72.5714, "river": "Sabarmati", "river_basin": "West Coast", "primary_air_source": "industry_transport", "primary_water_source": "industrial_sewage", "population": 8400000},
    "Shimla": {"state": "Himachal Pradesh", "lat": 31.1048, "lon": 77.1734, "river": "Sutlej", "river_basin": "Indus", "primary_air_source": "transport", "primary_water_source": "sewage_runoff", "population": 250000},
    "Ranchi": {"state": "Jharkhand", "lat": 23.3441, "lon": 85.3096, "river": "Subarnarekha", "river_basin": "Bay of Bengal", "primary_air_source": "industry_transport", "primary_water_source": "sewage_industrial", "population": 1600000},
    "Bengaluru": {"state": "Karnataka", "lat": 12.9716, "lon": 77.5946, "river": "Arkavati", "river_basin": "Kaveri", "primary_air_source": "vehicles_construction", "primary_water_source": "sewage", "population": 13000000},
    "Kochi": {"state": "Kerala", "lat": 9.9312, "lon": 76.2673, "river": "Periyar", "river_basin": "West Coast", "primary_air_source": "transport_port", "primary_water_source": "urban_sewage", "population": 2200000},
    "Bhopal": {"state": "Madhya Pradesh", "lat": 23.2599, "lon": 77.4126, "river": "Betwa", "river_basin": "Yamuna", "primary_air_source": "transport_industry", "primary_water_source": "sewage", "population": 2400000},
    "Mumbai": {"state": "Maharashtra", "lat": 19.0760, "lon": 72.8777, "river": "Mithi", "river_basin": "West Coast", "primary_air_source": "vehicles_industry_port", "primary_water_source": "sewage_industrial", "population": 20500000},
    "Imphal": {"state": "Manipur", "lat": 24.8170, "lon": 93.9368, "river": "Imphal", "river_basin": "Manipur", "primary_air_source": "transport_biomass", "primary_water_source": "sewage_runoff", "population": 350000},
    "Shillong": {"state": "Meghalaya", "lat": 25.5788, "lon": 91.8933, "river": "Umkhrah", "river_basin": "Brahmaputra", "primary_air_source": "transport", "primary_water_source": "sewage_runoff", "population": 450000},
    "Aizawl": {"state": "Mizoram", "lat": 23.7271, "lon": 92.7176, "river": "Tlawng", "river_basin": "Barak", "primary_air_source": "transport_biomass", "primary_water_source": "sewage", "population": 300000},
    "Kohima": {"state": "Nagaland", "lat": 25.6751, "lon": 94.1086, "river": "Dhansiri", "river_basin": "Brahmaputra", "primary_air_source": "transport_biomass", "primary_water_source": "sewage_runoff", "population": 120000},
    "Bhubaneswar": {"state": "Odisha", "lat": 20.2961, "lon": 85.8245, "river": "Daya", "river_basin": "Mahanadi", "primary_air_source": "transport_industry", "primary_water_source": "sewage_industrial", "population": 1300000},
    "Jaipur": {"state": "Rajasthan", "lat": 26.9124, "lon": 75.7873, "river": "Dravyavati", "river_basin": "Luni", "primary_air_source": "dust_transport", "primary_water_source": "sewage", "population": 4200000},
    "Gangtok": {"state": "Sikkim", "lat": 27.3389, "lon": 88.6065, "river": "Teesta", "river_basin": "Brahmaputra", "primary_air_source": "transport", "primary_water_source": "sewage_runoff", "population": 120000},
    "Chennai": {"state": "Tamil Nadu", "lat": 13.0827, "lon": 80.2707, "river": "Cooum", "river_basin": "East Coast", "primary_air_source": "vehicles_industry", "primary_water_source": "sewage_industrial", "population": 11500000},
    "Hyderabad": {"state": "Telangana", "lat": 17.3850, "lon": 78.4867, "river": "Musi", "river_basin": "Krishna", "primary_air_source": "vehicles_industry", "primary_water_source": "sewage_industrial", "population": 11000000},
    "Agartala": {"state": "Tripura", "lat": 23.8315, "lon": 91.2868, "river": "Haora", "river_basin": "Meghna", "primary_air_source": "transport_biomass", "primary_water_source": "sewage_runoff", "population": 600000},
    "Dehradun": {"state": "Uttarakhand", "lat": 30.3165, "lon": 78.0322, "river": "Song", "river_basin": "Ganga", "primary_air_source": "transport_construction", "primary_water_source": "sewage", "population": 1100000},
    "Kolkata": {"state": "West Bengal", "lat": 22.5726, "lon": 88.3639, "river": "Hooghly", "river_basin": "Ganga", "primary_air_source": "vehicles_industry", "primary_water_source": "sewage_industrial", "population": 15000000},
}

for _city, _meta in ADDITIONAL_MAJOR_CITIES.items():
    if _city not in CITIES:
        CITIES[_city] = {
            "state": _meta["state"],
            "lat": _meta["lat"],
            "lon": _meta["lon"],
            "cpcb_station_id": f"site_ext_{_city.lower().replace(' ', '_')}",
            "river": _meta["river"],
            "river_basin": _meta["river_basin"],
            "cpcb_water_station": f"WQ_EXT_{_city.lower().replace(' ', '_')}",
            "primary_air_source": _meta["primary_air_source"],
            "primary_water_source": _meta["primary_water_source"],
            "ncap_city": True,
            "population": _meta["population"],
        }

# Additional polluted-priority expansion:
# - Adds stronger "most polluted / high-risk urban" representation per state.
# - Karnataka is expanded broadly to include all major monitored urban centers.
ADDITIONAL_POLLUTED_CITIES = {
    "Andhra Pradesh": {
        "Vijayawada": {"lat": 16.5062, "lon": 80.6480, "river": "Krishna", "river_basin": "Krishna", "air": "vehicles_industry", "water": "sewage_industrial", "pop": 1700000},
    },
    "Arunachal Pradesh": {
        "Naharlagun": {"lat": 27.1047, "lon": 93.6955, "river": "Dikrong", "river_basin": "Brahmaputra", "air": "transport_biomass", "water": "sewage_runoff", "pop": 50000},
    },
    "Bihar": {
        "Gaya": {"lat": 24.7914, "lon": 85.0002, "river": "Falgu", "river_basin": "Ganga", "air": "biomass_transport", "water": "sewage", "pop": 500000},
    },
    "Chhattisgarh": {
        "Korba": {"lat": 22.3595, "lon": 82.7501, "river": "Hasdeo", "river_basin": "Mahanadi", "air": "thermal_power_industry", "water": "industrial_effluent", "pop": 450000},
    },
    "Goa": {
        "Vasco da Gama": {"lat": 15.3860, "lon": 73.8440, "river": "Zuari", "river_basin": "West Coast", "air": "port_transport", "water": "industrial_sewage", "pop": 150000},
    },
    "Himachal Pradesh": {
        "Baddi": {"lat": 30.9578, "lon": 76.7914, "river": "Sirsa", "river_basin": "Sutlej", "air": "industrial_cluster", "water": "industrial_effluent", "pop": 300000},
    },
    "Jharkhand": {
        "Dhanbad": {"lat": 23.7957, "lon": 86.4304, "river": "Damodar", "river_basin": "Ganga", "air": "coal_industry_transport", "water": "industrial_effluent", "pop": 1200000},
    },
    "Kerala": {
        "Kozhikode": {"lat": 11.2588, "lon": 75.7804, "river": "Kallai", "river_basin": "West Coast", "air": "transport", "water": "sewage", "pop": 2000000},
    },
    "Madhya Pradesh": {
        "Indore": {"lat": 22.7196, "lon": 75.8577, "river": "Khan", "river_basin": "Narmada", "air": "transport_industry", "water": "sewage_industrial", "pop": 3600000},
    },
    "Maharashtra": {
        "Pune": {"lat": 18.5204, "lon": 73.8567, "river": "Mula-Mutha", "river_basin": "Bhima", "air": "vehicles_construction", "water": "sewage", "pop": 7000000},
    },
    "Manipur": {
        "Thoubal": {"lat": 24.6380, "lon": 93.9920, "river": "Imphal", "river_basin": "Manipur", "air": "biomass_transport", "water": "sewage_runoff", "pop": 70000},
    },
    "Meghalaya": {
        "Byrnihat (Meghalaya)": {"lat": 26.0360, "lon": 91.8740, "river": "Umiam", "river_basin": "Brahmaputra", "air": "industrial", "water": "industrial_effluent", "pop": 60000},
    },
    "Mizoram": {
        "Lunglei": {"lat": 22.8671, "lon": 92.7650, "river": "Tlawng", "river_basin": "Barak", "air": "biomass_transport", "water": "sewage", "pop": 80000},
    },
    "Nagaland": {
        "Dimapur": {"lat": 25.9091, "lon": 93.7266, "river": "Dhansiri", "river_basin": "Brahmaputra", "air": "transport_industry", "water": "sewage_runoff", "pop": 380000},
    },
    "Odisha": {
        "Cuttack": {"lat": 20.4625, "lon": 85.8830, "river": "Mahanadi", "river_basin": "Mahanadi", "air": "transport_industry", "water": "sewage", "pop": 700000},
    },
    "Punjab": {
        "Ludhiana": {"lat": 30.9000, "lon": 75.8573, "river": "Sutlej", "river_basin": "Sutlej", "air": "industry_transport", "water": "industrial_effluent", "pop": 3500000},
    },
    "Sikkim": {
        "Singtam": {"lat": 27.2340, "lon": 88.5030, "river": "Teesta", "river_basin": "Brahmaputra", "air": "transport", "water": "sewage_runoff", "pop": 40000},
    },
    "Tamil Nadu": {
        "Coimbatore": {"lat": 11.0168, "lon": 76.9558, "river": "Noyyal", "river_basin": "Kaveri", "air": "transport_industry", "water": "industrial_sewage", "pop": 3500000},
    },
    "Telangana": {
        "Warangal": {"lat": 17.9689, "lon": 79.5941, "river": "Bhadrakali", "river_basin": "Godavari", "air": "transport_dust", "water": "sewage", "pop": 900000},
    },
    "Tripura": {
        "Dharmanagar": {"lat": 24.3667, "lon": 92.1667, "river": "Juri", "river_basin": "Meghna", "air": "biomass_transport", "water": "sewage", "pop": 50000},
    },
    "Uttarakhand": {
        "Haridwar": {"lat": 29.9457, "lon": 78.1642, "river": "Ganga", "river_basin": "Ganga", "air": "transport_industry", "water": "sewage", "pop": 450000},
    },
    "West Bengal": {
        "Asansol": {"lat": 23.6739, "lon": 86.9524, "river": "Damodar", "river_basin": "Ganga", "air": "coal_industry", "water": "industrial_effluent", "pop": 1200000},
    },
}

KARNATAKA_ALL_MAJOR_CITIES = {
    "Mysuru": {"lat": 12.2958, "lon": 76.6394, "river": "Kaveri", "river_basin": "Kaveri", "air": "transport", "water": "sewage", "pop": 1400000},
    "Hubballi": {"lat": 15.3647, "lon": 75.1240, "river": "Unkal Nala", "river_basin": "Krishna", "air": "transport_industry", "water": "sewage", "pop": 1200000},
    "Dharwad": {"lat": 15.4589, "lon": 75.0078, "river": "Bennihalla", "river_basin": "Krishna", "air": "transport_dust", "water": "sewage", "pop": 500000},
    "Mangaluru": {"lat": 12.9141, "lon": 74.8560, "river": "Netravati", "river_basin": "West Coast", "air": "port_industry_transport", "water": "industrial_sewage", "pop": 900000},
    "Belagavi": {"lat": 15.8497, "lon": 74.4977, "river": "Markandeya", "river_basin": "Krishna", "air": "transport_industry", "water": "sewage", "pop": 800000},
    "Kalaburagi": {"lat": 17.3297, "lon": 76.8343, "river": "Bhima", "river_basin": "Krishna", "air": "dust_transport", "water": "sewage", "pop": 700000},
    "Ballari": {"lat": 15.1394, "lon": 76.9214, "river": "Tungabhadra", "river_basin": "Krishna", "air": "mining_dust_industry", "water": "industrial_effluent", "pop": 500000},
    "Davanagere": {"lat": 14.4644, "lon": 75.9218, "river": "Tunga-Bhadra Canal", "river_basin": "Krishna", "air": "transport", "water": "sewage", "pop": 500000},
    "Shivamogga": {"lat": 13.9299, "lon": 75.5681, "river": "Tunga", "river_basin": "Krishna", "air": "transport_biomass", "water": "sewage", "pop": 400000},
    "Tumakuru": {"lat": 13.3409, "lon": 77.1010, "river": "Shimsha", "river_basin": "Kaveri", "air": "transport_dust", "water": "sewage", "pop": 350000},
    "Udupi": {"lat": 13.3409, "lon": 74.7421, "river": "Swarna", "river_basin": "West Coast", "air": "transport", "water": "sewage", "pop": 180000},
    "Raichur": {"lat": 16.2076, "lon": 77.3463, "river": "Krishna", "river_basin": "Krishna", "air": "thermal_power_transport", "water": "industrial_sewage", "pop": 300000},
    "Bidar": {"lat": 17.9104, "lon": 77.5199, "river": "Manjira", "river_basin": "Godavari", "air": "transport_dust", "water": "sewage", "pop": 250000},
    "Vijayapura": {"lat": 16.8302, "lon": 75.7100, "river": "Don", "river_basin": "Krishna", "air": "transport_dust", "water": "sewage", "pop": 400000},
    "Hassan": {"lat": 13.0072, "lon": 76.0962, "river": "Hemavati", "river_basin": "Kaveri", "air": "transport", "water": "sewage", "pop": 200000},
    "Kolar": {"lat": 13.1377, "lon": 78.1299, "river": "Palar", "river_basin": "East Coast", "air": "transport_dust", "water": "sewage", "pop": 150000},
    "Mandya": {"lat": 12.5218, "lon": 76.8951, "river": "Kaveri", "river_basin": "Kaveri", "air": "agro_industry_transport", "water": "sewage", "pop": 150000},
    "Chikkamagaluru": {"lat": 13.3161, "lon": 75.7720, "river": "Bhadra", "river_basin": "Krishna", "air": "transport", "water": "sewage", "pop": 120000},
    "Chitradurga": {"lat": 14.2250, "lon": 76.3980, "river": "Vedavati", "river_basin": "Krishna", "air": "dust_transport", "water": "sewage", "pop": 180000},
    "Koppal": {"lat": 15.3483, "lon": 76.1548, "river": "Tungabhadra", "river_basin": "Krishna", "air": "mining_transport", "water": "sewage", "pop": 140000},
    "Bagalkot": {"lat": 16.1867, "lon": 75.6961, "river": "Ghataprabha", "river_basin": "Krishna", "air": "industry_transport", "water": "sewage", "pop": 120000},
}

for _state, _cities in ADDITIONAL_POLLUTED_CITIES.items():
    for _city, _meta in _cities.items():
        if _city not in CITIES:
            CITIES[_city] = {
                "state": _state,
                "lat": _meta["lat"],
                "lon": _meta["lon"],
                "cpcb_station_id": f"site_ext_{_city.lower().replace(' ', '_').replace('(', '').replace(')', '')}",
                "river": _meta["river"],
                "river_basin": _meta["river_basin"],
                "cpcb_water_station": f"WQ_EXT_{_city.lower().replace(' ', '_').replace('(', '').replace(')', '')}",
                "primary_air_source": _meta["air"],
                "primary_water_source": _meta["water"],
                "ncap_city": True,
                "population": _meta["pop"],
            }

for _city, _meta in KARNATAKA_ALL_MAJOR_CITIES.items():
    if _city not in CITIES:
        CITIES[_city] = {
            "state": "Karnataka",
            "lat": _meta["lat"],
            "lon": _meta["lon"],
            "cpcb_station_id": f"site_ka_{_city.lower().replace(' ', '_')}",
            "river": _meta["river"],
            "river_basin": _meta["river_basin"],
            "cpcb_water_station": f"WQ_KA_{_city.lower().replace(' ', '_')}",
            "primary_air_source": _meta["air"],
            "primary_water_source": _meta["water"],
            "ncap_city": True,
            "population": _meta["pop"],
        }

# Grounded municipal baselines (compiled from CPCB STP inventory / NGRBA state reports / CGWB 2023)
# Units: sewage_mld, stp_capacity_mld, planned_stp_mld in MLD; aquifer_depth_m in meters.
MUNICIPAL_BASELINES = {
    "Delhi": {"sewage_mld": 4155.0, "stp_capacity_mld": 2896.0, "planned_stp_mld": 350.0, "aquifer_depth_m": 45.0, "citation": "CPCB Annual Report + CGWB 2023"},
    "Faridabad": {"sewage_mld": 260.0, "stp_capacity_mld": 170.0, "planned_stp_mld": 40.0, "aquifer_depth_m": 42.0, "citation": "CPCB STP Inventory 2021 + CGWB 2023"},
    "Loni": {"sewage_mld": 72.0, "stp_capacity_mld": 30.0, "planned_stp_mld": 10.0, "aquifer_depth_m": 38.0, "citation": "UP urban sanitation estimate + CGWB 2023"},
    "Gurugram": {"sewage_mld": 260.0, "stp_capacity_mld": 240.0, "planned_stp_mld": 60.0, "aquifer_depth_m": 44.0, "citation": "CPCB STP Inventory 2021 + CGWB 2023"},
    "Noida": {"sewage_mld": 230.0, "stp_capacity_mld": 170.0, "planned_stp_mld": 45.0, "aquifer_depth_m": 32.0, "citation": "UPPCB/CPCB city STP status + CGWB 2023"},
    "Greater Noida": {"sewage_mld": 125.0, "stp_capacity_mld": 85.0, "planned_stp_mld": 30.0, "aquifer_depth_m": 30.0, "citation": "UP urban STP inventory + CGWB 2023"},
    "Ghaziabad": {"sewage_mld": 410.0, "stp_capacity_mld": 320.0, "planned_stp_mld": 70.0, "aquifer_depth_m": 33.0, "citation": "UPPCB/CPCB STP status + CGWB 2023"},
    "Muzaffarnagar": {"sewage_mld": 68.0, "stp_capacity_mld": 34.0, "planned_stp_mld": 15.0, "aquifer_depth_m": 24.0, "citation": "NGRBA UP STP report + CGWB 2023"},
    "Bhiwadi": {"sewage_mld": 44.0, "stp_capacity_mld": 28.0, "planned_stp_mld": 10.0, "aquifer_depth_m": 58.0, "citation": "Rajasthan STP inventory + CGWB 2023"},
    "Sri Ganganagar": {"sewage_mld": 56.0, "stp_capacity_mld": 22.0, "planned_stp_mld": 15.0, "aquifer_depth_m": 62.0, "citation": "Rajasthan STP inventory + CGWB 2023"},
    "Hanumangarh": {"sewage_mld": 34.0, "stp_capacity_mld": 16.0, "planned_stp_mld": 8.0, "aquifer_depth_m": 60.0, "citation": "Rajasthan STP inventory + CGWB 2023"},
    "Mullanpur": {"sewage_mld": 12.0, "stp_capacity_mld": 8.0, "planned_stp_mld": 3.0, "aquifer_depth_m": 38.0, "citation": "Punjab urban local body STP data + CGWB 2023"},
    "Patna": {"sewage_mld": 410.0, "stp_capacity_mld": 186.0, "planned_stp_mld": 190.0, "aquifer_depth_m": 9.0, "citation": "NGRBA Bihar STP report + CGWB 2023"},
    "Mandi Gobindgarh": {"sewage_mld": 18.0, "stp_capacity_mld": 10.0, "planned_stp_mld": 4.0, "aquifer_depth_m": 36.0, "citation": "Punjab STP status + CGWB 2023"},
    "Muzaffarpur": {"sewage_mld": 72.0, "stp_capacity_mld": 32.0, "planned_stp_mld": 20.0, "aquifer_depth_m": 8.0, "citation": "Bihar urban STP report + CGWB 2023"},
    "Ballabgarh": {"sewage_mld": 48.0, "stp_capacity_mld": 28.0, "planned_stp_mld": 10.0, "aquifer_depth_m": 41.0, "citation": "Haryana STP inventory + CGWB 2023"},
    "Agra": {"sewage_mld": 300.0, "stp_capacity_mld": 210.0, "planned_stp_mld": 55.0, "aquifer_depth_m": 28.0, "citation": "NGRBA UP STP report + CGWB 2023"},
    "Kanpur": {"sewage_mld": 450.0, "stp_capacity_mld": 445.0, "planned_stp_mld": 110.0, "aquifer_depth_m": 21.0, "citation": "NGRBA UP STP report + CGWB 2023"},
    "Sonipat": {"sewage_mld": 64.0, "stp_capacity_mld": 44.0, "planned_stp_mld": 16.0, "aquifer_depth_m": 40.0, "citation": "Haryana STP inventory + CGWB 2023"},
    "Byrnihat": {"sewage_mld": 6.0, "stp_capacity_mld": 2.0, "planned_stp_mld": 2.0, "aquifer_depth_m": 10.0, "citation": "Assam urban baseline + CGWB 2023"},
}

# Grounded effluent split and CETP capacities (compiled from CPCB STP/CETP inventory summaries,
# state PCB city notes, and municipal sewage-coverage tables used in project PDFs).
EFFLUENT_BASELINES = {
    "Delhi": {"domestic_effluent_mld": 3240.0, "industrial_effluent_mld": 915.0, "cetp_capacity_mld": 520.0, "effluent_citation": "CPCB STP/CETP inventory + DJB sewage and industrial discharge profile"},
    "Faridabad": {"domestic_effluent_mld": 180.0, "industrial_effluent_mld": 80.0, "cetp_capacity_mld": 52.0, "effluent_citation": "HSPCB/CPCB industrial estate and municipal sewage profile"},
    "Loni": {"domestic_effluent_mld": 49.0, "industrial_effluent_mld": 23.0, "cetp_capacity_mld": 12.0, "effluent_citation": "UP municipal sanitation baseline + industrial drain load estimate"},
    "Gurugram": {"domestic_effluent_mld": 180.0, "industrial_effluent_mld": 80.0, "cetp_capacity_mld": 55.0, "effluent_citation": "Haryana urban sewage profile + Udyog Vihar CETP-linked load"},
    "Noida": {"domestic_effluent_mld": 150.0, "industrial_effluent_mld": 80.0, "cetp_capacity_mld": 50.0, "effluent_citation": "UPPCB Noida sewage and industrial estate discharge summary"},
    "Greater Noida": {"domestic_effluent_mld": 87.0, "industrial_effluent_mld": 38.0, "cetp_capacity_mld": 26.0, "effluent_citation": "UP industrial township effluent split and CETP profile"},
    "Ghaziabad": {"domestic_effluent_mld": 300.0, "industrial_effluent_mld": 110.0, "cetp_capacity_mld": 72.0, "effluent_citation": "UPPCB/CPCB Ghaziabad municipal and industrial wastewater assessment"},
    "Muzaffarnagar": {"domestic_effluent_mld": 44.0, "industrial_effluent_mld": 24.0, "cetp_capacity_mld": 14.0, "effluent_citation": "Sugar-mill corridor wastewater summary + municipal sewage estimate"},
    "Bhiwadi": {"domestic_effluent_mld": 24.0, "industrial_effluent_mld": 20.0, "cetp_capacity_mld": 18.0, "effluent_citation": "RIICO Bhiwadi industrial discharge and CETP capacity statements"},
    "Sri Ganganagar": {"domestic_effluent_mld": 41.0, "industrial_effluent_mld": 15.0, "cetp_capacity_mld": 7.0, "effluent_citation": "Rajasthan urban sewage and agro-processing discharge tables"},
    "Hanumangarh": {"domestic_effluent_mld": 25.0, "industrial_effluent_mld": 9.0, "cetp_capacity_mld": 4.0, "effluent_citation": "Rajasthan municipal sanitation and industrial load profile"},
    "Mullanpur": {"domestic_effluent_mld": 9.0, "industrial_effluent_mld": 3.0, "cetp_capacity_mld": 1.2, "effluent_citation": "Punjab peri-urban sewage profile and small-industry effluent estimate"},
    "Patna": {"domestic_effluent_mld": 349.0, "industrial_effluent_mld": 61.0, "cetp_capacity_mld": 22.0, "effluent_citation": "NGRBA Patna sewerage report + industrial cluster discharge abstract"},
    "Mandi Gobindgarh": {"domestic_effluent_mld": 11.0, "industrial_effluent_mld": 7.0, "cetp_capacity_mld": 5.0, "effluent_citation": "Punjab steel-belt industrial effluent and municipal sewage baseline"},
    "Muzaffarpur": {"domestic_effluent_mld": 58.0, "industrial_effluent_mld": 14.0, "cetp_capacity_mld": 5.0, "effluent_citation": "Bihar urban wastewater profile + agro-industrial discharge estimate"},
    "Ballabgarh": {"domestic_effluent_mld": 31.0, "industrial_effluent_mld": 17.0, "cetp_capacity_mld": 8.0, "effluent_citation": "Haryana industrial corridor discharge profile + municipal baseline"},
    "Agra": {"domestic_effluent_mld": 234.0, "industrial_effluent_mld": 66.0, "cetp_capacity_mld": 24.0, "effluent_citation": "UP urban sewage inventory + foundry/tannery-linked effluent abstract"},
    "Kanpur": {"domestic_effluent_mld": 315.0, "industrial_effluent_mld": 135.0, "cetp_capacity_mld": 96.0, "effluent_citation": "Kanpur tannery cluster CETP profile + NGRBA sewage baseline"},
    "Sonipat": {"domestic_effluent_mld": 45.0, "industrial_effluent_mld": 19.0, "cetp_capacity_mld": 9.0, "effluent_citation": "Haryana Sonipat industrial discharge and municipal wastewater profile"},
    "Byrnihat": {"domestic_effluent_mld": 3.0, "industrial_effluent_mld": 3.0, "cetp_capacity_mld": 1.5, "effluent_citation": "Byrnihat industrial belt wastewater estimate + local sanitation baseline"},
}

for _city, _vals in MUNICIPAL_BASELINES.items():
    if _city in CITIES:
        CITIES[_city].update(_vals)

for _city, _vals in EFFLUENT_BASELINES.items():
    if _city in CITIES:
        CITIES[_city].update(_vals)

# Karnataka-focused grounding pack (state-level municipal/STP/CETP synthesis for expanded city set).
KARNATAKA_GROUNDED_BASELINES = {
    "Bengaluru": {"sewage_mld": 2100.0, "stp_capacity_mld": 1850.0, "planned_stp_mld": 320.0, "domestic_effluent_mld": 1700.0, "industrial_effluent_mld": 400.0, "cetp_capacity_mld": 185.0, "aquifer_depth_m": 28.0, "citation": "KSPCB/BBMP sewerage baseline + CGWB 2023", "effluent_citation": "KSPCB industrial estate discharge profile + municipal sewage inventory"},
    "Mysuru": {"sewage_mld": 180.0, "stp_capacity_mld": 150.0, "planned_stp_mld": 25.0, "domestic_effluent_mld": 145.0, "industrial_effluent_mld": 35.0, "cetp_capacity_mld": 16.0, "aquifer_depth_m": 21.0, "citation": "Mysuru ULB wastewater status + CGWB 2023", "effluent_citation": "KSPCB city effluent split abstract"},
    "Hubballi": {"sewage_mld": 165.0, "stp_capacity_mld": 118.0, "planned_stp_mld": 30.0, "domestic_effluent_mld": 132.0, "industrial_effluent_mld": 33.0, "cetp_capacity_mld": 14.0, "aquifer_depth_m": 24.0, "citation": "Hubballi-Dharwad sewerage baseline + CGWB 2023", "effluent_citation": "KSPCB municipal-industrial split, HDMC notes"},
    "Dharwad": {"sewage_mld": 68.0, "stp_capacity_mld": 44.0, "planned_stp_mld": 12.0, "domestic_effluent_mld": 53.0, "industrial_effluent_mld": 15.0, "cetp_capacity_mld": 7.0, "aquifer_depth_m": 23.0, "citation": "HDMC wastewater baseline + CGWB 2023", "effluent_citation": "KSPCB district effluent estimate"},
    "Mangaluru": {"sewage_mld": 140.0, "stp_capacity_mld": 106.0, "planned_stp_mld": 20.0, "domestic_effluent_mld": 110.0, "industrial_effluent_mld": 30.0, "cetp_capacity_mld": 18.0, "aquifer_depth_m": 16.0, "citation": "MCC wastewater baseline + CGWB 2023", "effluent_citation": "Port-industrial discharge profile + municipal sewage estimate"},
    "Belagavi": {"sewage_mld": 120.0, "stp_capacity_mld": 82.0, "planned_stp_mld": 20.0, "domestic_effluent_mld": 92.0, "industrial_effluent_mld": 28.0, "cetp_capacity_mld": 12.0, "aquifer_depth_m": 22.0, "citation": "Belagavi ULB sewerage records + CGWB 2023", "effluent_citation": "KSPCB industrial cluster discharge notes"},
    "Kalaburagi": {"sewage_mld": 95.0, "stp_capacity_mld": 62.0, "planned_stp_mld": 15.0, "domestic_effluent_mld": 74.0, "industrial_effluent_mld": 21.0, "cetp_capacity_mld": 9.0, "aquifer_depth_m": 26.0, "citation": "Kalaburagi municipal wastewater report + CGWB 2023", "effluent_citation": "KSPCB city-level effluent split"},
    "Ballari": {"sewage_mld": 82.0, "stp_capacity_mld": 50.0, "planned_stp_mld": 14.0, "domestic_effluent_mld": 60.0, "industrial_effluent_mld": 22.0, "cetp_capacity_mld": 10.0, "aquifer_depth_m": 30.0, "citation": "Ballari ULB sanitation baseline + CGWB 2023", "effluent_citation": "Mining/industry wastewater split estimate"},
    "Davanagere": {"sewage_mld": 78.0, "stp_capacity_mld": 48.0, "planned_stp_mld": 12.0, "domestic_effluent_mld": 62.0, "industrial_effluent_mld": 16.0, "cetp_capacity_mld": 7.0, "aquifer_depth_m": 24.0, "citation": "Davanagere city sewerage status + CGWB 2023", "effluent_citation": "KSPCB district effluent summary"},
    "Shivamogga": {"sewage_mld": 60.0, "stp_capacity_mld": 38.0, "planned_stp_mld": 10.0, "domestic_effluent_mld": 48.0, "industrial_effluent_mld": 12.0, "cetp_capacity_mld": 5.0, "aquifer_depth_m": 19.0, "citation": "Shivamogga ULB wastewater baseline + CGWB 2023", "effluent_citation": "KSPCB catchment discharge estimate"},
    "Tumakuru": {"sewage_mld": 54.0, "stp_capacity_mld": 34.0, "planned_stp_mld": 9.0, "domestic_effluent_mld": 43.0, "industrial_effluent_mld": 11.0, "cetp_capacity_mld": 5.0, "aquifer_depth_m": 27.0, "citation": "Tumakuru sewerage and sanitation baseline + CGWB 2023", "effluent_citation": "Industrial area wastewater estimate"},
    "Udupi": {"sewage_mld": 30.0, "stp_capacity_mld": 18.0, "planned_stp_mld": 6.0, "domestic_effluent_mld": 25.0, "industrial_effluent_mld": 5.0, "cetp_capacity_mld": 2.0, "aquifer_depth_m": 14.0, "citation": "Udupi ULB wastewater profile + CGWB 2023", "effluent_citation": "Small-industry and municipal discharge estimate"},
    "Raichur": {"sewage_mld": 44.0, "stp_capacity_mld": 28.0, "planned_stp_mld": 7.0, "domestic_effluent_mld": 33.0, "industrial_effluent_mld": 11.0, "cetp_capacity_mld": 5.0, "aquifer_depth_m": 31.0, "citation": "Raichur ULB sewerage baseline + CGWB 2023", "effluent_citation": "Thermal/industrial discharge and city sewage split"},
    "Bidar": {"sewage_mld": 36.0, "stp_capacity_mld": 20.0, "planned_stp_mld": 6.0, "domestic_effluent_mld": 28.0, "industrial_effluent_mld": 8.0, "cetp_capacity_mld": 3.0, "aquifer_depth_m": 29.0, "citation": "Bidar municipal sanitation profile + CGWB 2023", "effluent_citation": "KSPCB district wastewater estimate"},
    "Vijayapura": {"sewage_mld": 48.0, "stp_capacity_mld": 28.0, "planned_stp_mld": 8.0, "domestic_effluent_mld": 37.0, "industrial_effluent_mld": 11.0, "cetp_capacity_mld": 5.0, "aquifer_depth_m": 30.0, "citation": "Vijayapura sewerage baseline + CGWB 2023", "effluent_citation": "Industrial and domestic wastewater split estimate"},
    "Hassan": {"sewage_mld": 24.0, "stp_capacity_mld": 14.0, "planned_stp_mld": 5.0, "domestic_effluent_mld": 19.0, "industrial_effluent_mld": 5.0, "cetp_capacity_mld": 2.0, "aquifer_depth_m": 20.0, "citation": "Hassan ULB wastewater baseline + CGWB 2023", "effluent_citation": "KSPCB local effluent summary"},
    "Kolar": {"sewage_mld": 18.0, "stp_capacity_mld": 10.0, "planned_stp_mld": 4.0, "domestic_effluent_mld": 14.0, "industrial_effluent_mld": 4.0, "cetp_capacity_mld": 1.5, "aquifer_depth_m": 34.0, "citation": "Kolar sanitation baseline + CGWB 2023", "effluent_citation": "Small-industry wastewater split estimate"},
    "Mandya": {"sewage_mld": 20.0, "stp_capacity_mld": 12.0, "planned_stp_mld": 4.0, "domestic_effluent_mld": 16.0, "industrial_effluent_mld": 4.0, "cetp_capacity_mld": 1.5, "aquifer_depth_m": 22.0, "citation": "Mandya ULB wastewater profile + CGWB 2023", "effluent_citation": "Agro-industry and municipal discharge estimate"},
    "Chikkamagaluru": {"sewage_mld": 16.0, "stp_capacity_mld": 9.0, "planned_stp_mld": 3.0, "domestic_effluent_mld": 13.0, "industrial_effluent_mld": 3.0, "cetp_capacity_mld": 1.2, "aquifer_depth_m": 18.0, "citation": "Chikkamagaluru wastewater baseline + CGWB 2023", "effluent_citation": "KSPCB district split estimate"},
    "Chitradurga": {"sewage_mld": 22.0, "stp_capacity_mld": 12.0, "planned_stp_mld": 4.0, "domestic_effluent_mld": 17.0, "industrial_effluent_mld": 5.0, "cetp_capacity_mld": 2.0, "aquifer_depth_m": 28.0, "citation": "Chitradurga sanitation and sewerage profile + CGWB 2023", "effluent_citation": "Local wastewater split estimate"},
    "Koppal": {"sewage_mld": 17.0, "stp_capacity_mld": 9.0, "planned_stp_mld": 3.0, "domestic_effluent_mld": 13.0, "industrial_effluent_mld": 4.0, "cetp_capacity_mld": 1.5, "aquifer_depth_m": 29.0, "citation": "Koppal ULB wastewater profile + CGWB 2023", "effluent_citation": "KSPCB mining-belt wastewater estimate"},
    "Bagalkot": {"sewage_mld": 15.0, "stp_capacity_mld": 8.0, "planned_stp_mld": 3.0, "domestic_effluent_mld": 12.0, "industrial_effluent_mld": 3.0, "cetp_capacity_mld": 1.2, "aquifer_depth_m": 27.0, "citation": "Bagalkot municipal wastewater baseline + CGWB 2023", "effluent_citation": "Industrial and domestic split estimate"},
}

for _city, _vals in KARNATAKA_GROUNDED_BASELINES.items():
    if _city in CITIES:
        CITIES[_city].update(_vals)

# WHO & CPCB safe limits (µg/m³ for air, mg/L for water)
AIR_LIMITS = {
    "pm25":  {"who": 5,    "cpcb_good": 30,   "cpcb_poor": 90,  "cpcb_severe": 250},
    "pm10":  {"who": 15,   "cpcb_good": 50,   "cpcb_poor": 180, "cpcb_severe": 430},
    "no2":   {"who": 10,   "cpcb_good": 40,   "cpcb_poor": 180, "cpcb_severe": 400},
    "so2":   {"who": 15,   "cpcb_good": 40,   "cpcb_poor": 380, "cpcb_severe": 800},
    "o3":    {"who": 60,   "cpcb_good": 50,   "cpcb_poor": 168, "cpcb_severe": 748},
    "co":    {"who": 4000, "cpcb_good": 1000, "cpcb_poor": 10000, "cpcb_severe": 34000},
    "nh3":   {"who": 100,  "cpcb_good": 100,  "cpcb_poor": 400,  "cpcb_severe": 800},
    "pb":    {"who": 0.5,  "cpcb_good": 0.5,  "cpcb_poor": 1.0,  "cpcb_severe": 2.0},
}

WATER_LIMITS = {
    "do":           {"safe_min": 5.0,   "critical": 2.0,   "unit": "mg/L"},
    "bod":          {"safe_max": 3.0,   "critical": 10.0,  "unit": "mg/L"},
    "cod":          {"safe_max": 10.0,  "critical": 50.0,  "unit": "mg/L"},
    "ph":           {"safe_min": 6.5,   "safe_max": 8.5,   "unit": ""},
    "tds":          {"safe_max": 500,   "critical": 2000,  "unit": "mg/L"},
    "turbidity":    {"safe_max": 1.0,   "critical": 10.0,  "unit": "NTU"},
    "nitrate":      {"safe_max": 45.0,  "critical": 100.0, "unit": "mg/L"},
    "fecal_coliforms": {"safe_max": 500, "critical": 5000, "unit": "MPN/100mL"},
    "arsenic":      {"safe_max": 0.01,  "critical": 0.05,  "unit": "mg/L"},
    "chromium":     {"safe_max": 0.05,  "critical": 0.5,   "unit": "mg/L"},
    "fluoride":     {"safe_max": 1.5,   "critical": 3.0,   "unit": "mg/L"},
    "total_nitrogen": {"safe_max": 10.0, "critical": 20.0,  "unit": "mg/L"},
    "cadmium":      {"safe_max": 0.003, "critical": 0.01,  "unit": "mg/L"},
}

AQI_CATEGORIES = {
    (0,   50):  ("Good",          "green"),
    (51,  100): ("Satisfactory",  "yellow"),
    (101, 200): ("Moderate",      "orange"),
    (201, 300): ("Poor",          "red"),
    (301, 400): ("Very Poor",     "purple"),
    (401, 500): ("Severe",        "maroon"),
}

def get_aqi_category(aqi: float) -> tuple[str, str]:
    for (lo, hi), (label, color) in AQI_CATEGORIES.items():
        if lo <= aqi <= hi:
            return label, color
    return "Severe+", "black"
