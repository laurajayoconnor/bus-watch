"""
Region 6 (Inner West Sydney) bus routes
Based on Transit Systems operation area
"""

REGION_6_ROUTES = [
    # 400 series - Inner West main routes
    '406', '407', '408', '409', 
    '410', '412', '413', '414', '415', '416', '418',
    '420', '422', '423', '425', '426', '427', '428',
    '430', '431', '432', '433', '434', '435', '436', '437', '438', '438X', '439',
    '440', '441', '442', '443', '444', '445',
    '461', '462', '463', '464', '466', '470', '480', '483',
    '490', '491', '492', '493', '494', '495',
    
    # 500 series - Ryde to City and surrounds
    '500', '500X', '501', '502', '503', '504', '505', '506', '507', '508',
    '510', '513', '515', '516', '517', '518', '520',
    '521', '522', '523', '524', '525', '526', '527', '528', '529',
    '530', '531', '533', '534', '535', '536',
    
    # L series (Light Rail replacement during construction)
    'L23', 'L24', 'L25', 'L26', 'L27', 'L28', 'L29',
    'L37', 'L38', 'L39',
    
    # M series - Metro feeder routes
    'M10', 'M20', 'M30', 'M41', 'M50', 'M52',
    
    # X series - Express routes
    'X04', 'X06', 'X07', 'X09', 'X10', 'X15', 'X18',
    'X23', 'X24', 'X25', 'X26', 'X28',
    'X39', 'X40', 'X49', 'X50', 'X73', 'X74', 'X77', 'X84', 'X88', 'X92', 'X93', 'X94', 'X96'
]

def is_region_6_route(route_id):
    """Check if a route belongs to Region 6"""
    if not route_id:
        return False
    
    # Extract route number from route_id format (e.g., "2459_412" -> "412")
    if '_' in route_id:
        route_num = route_id.split('_')[1]
    else:
        route_num = route_id
    
    return route_num in REGION_6_ROUTES