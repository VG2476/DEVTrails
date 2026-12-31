"""Cities, areas and starting values. Coordinates are approximate area centres."""

ZONES = [
    # pincode, area, city, state, lat, lng
    ("560034", "Koramangala", "Bengaluru", "Karnataka", 12.9352, 77.6245),
    ("560102", "HSR Layout", "Bengaluru", "Karnataka", 12.9116, 77.6412),
    ("560066", "Whitefield", "Bengaluru", "Karnataka", 12.9698, 77.7500),
    ("560038", "Indiranagar", "Bengaluru", "Karnataka", 12.9719, 77.6412),
    ("560041", "Jayanagar", "Bengaluru", "Karnataka", 12.9250, 77.5938),
    ("600017", "T. Nagar", "Chennai", "Tamil Nadu", 13.0418, 80.2341),
    ("600020", "Adyar", "Chennai", "Tamil Nadu", 13.0012, 80.2565),
    ("600042", "Velachery", "Chennai", "Tamil Nadu", 12.9815, 80.2180),
    ("600040", "Anna Nagar", "Chennai", "Tamil Nadu", 13.0850, 80.2101),
    ("600004", "Mylapore", "Chennai", "Tamil Nadu", 13.0368, 80.2676),
    ("110001", "Connaught Place", "Delhi", "Delhi", 28.6315, 77.2167),
    ("110017", "Malviya Nagar", "Delhi", "Delhi", 28.5355, 77.2100),
    ("110024", "Lajpat Nagar", "Delhi", "Delhi", 28.5677, 77.2433),
    ("110085", "Rohini", "Delhi", "Delhi", 28.7159, 77.1170),
    ("110075", "Dwarka", "Delhi", "Delhi", 28.5921, 77.0460),
    ("400050", "Bandra West", "Mumbai", "Maharashtra", 19.0596, 72.8295),
    ("400053", "Andheri West", "Mumbai", "Maharashtra", 19.1364, 72.8296),
    ("400076", "Powai", "Mumbai", "Maharashtra", 19.1176, 72.9060),
    ("400014", "Dadar", "Mumbai", "Maharashtra", 19.0178, 72.8478),
    ("400001", "Fort", "Mumbai", "Maharashtra", 18.9388, 72.8354),
]

# Average daily earnings used until a worker has their own history. Editable in Settings.
CITY_BASELINE = {"Bengaluru": 900, "Chennai": 850, "Delhi": 950, "Mumbai": 1000}
