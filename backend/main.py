from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Tuple, Optional
import requests
import os
from dotenv import load_dotenv
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

# Load environment variables
load_dotenv()

app = FastAPI(title="Route Optimizer API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

HERE_API_KEY = os.getenv("HERE_API_KEY")

class Location(BaseModel):
    address: str
    coordinates: Tuple[float, float]

class PickupDeliveryPair(BaseModel):
    pickup: Location
    delivery: Location

class OptimizationRequest(BaseModel):
    depot: Location
    pairs: List[PickupDeliveryPair]
    num_vehicles: int = 1
    time_window: dict = {"start": "09:00", "end": "17:00"}
    stop_time: int = 5  # minutes at each stop

class RouteStop(BaseModel):
    node: int
    arrival_time: float
    location_type: str
    address: str
    coordinates: Tuple[float, float]

class VehicleRoute(BaseModel):
    vehicle_id: int
    total_time: float
    stops: List[RouteStop]

class OptimizationResponse(BaseModel):
    routes: List[VehicleRoute]
    total_distance: float
    total_time: float

def get_distance_matrix(coords: List[Tuple[float, float]], departure_time: str = None) -> Optional[tuple]:
    """Get travel time matrix using HERE API"""
    
    print(f"get_distance_matrix called with {len(coords)} coordinates")
    
    if not HERE_API_KEY:
        print("ERROR: HERE API key not configured")
        raise HTTPException(status_code=500, detail="HERE API key not configured")
    
    try:
        print("Making HERE API request...")
        url = "https://matrix.router.hereapi.com/v8/matrix"
        params = {
            "apiKey": HERE_API_KEY,
            "async": "false"  # Use synchronous request for smaller matrices
        }
        print(f"URL: {url}")
        print(f"Params: {params}")
        
        # Convert coordinates to HERE API format
        # Frontend sends [lng, lat], HERE API expects [lat, lng]
        origins = []
        destinations = []
        for lon, lat in coords:
            origins.append({"lat": lat, "lng": lon})
            destinations.append({"lat": lat, "lng": lon})
        
        # HERE API request body with traffic-aware routing
        import datetime
        # Use provided departure time or current time as fallback
        if departure_time:
            # Convert time window start to today's date with timezone
            today = datetime.datetime.now(datetime.timezone.utc).date()
            departure_datetime = datetime.datetime.combine(today, datetime.time.fromisoformat(departure_time))
            departure_datetime = departure_datetime.replace(tzinfo=datetime.timezone.utc)
            formatted_time = departure_datetime.strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            formatted_time = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        
        print(f"Formatted departure time: {formatted_time}")
        
        body = {
            "origins": origins,
            "destinations": destinations,
            "regionDefinition": {"type": "world"},
            "matrixAttributes": ["travelTimes", "distances"],
            "departureTime": formatted_time,  # Use user's start time for traffic-aware routing
            "routingMode": "fast",
            "transportMode": "car"
        }
        
        print(f"Request body: {body}")
        print("Sending request to HERE API...")
        
        response = requests.post(url, params=params, json=body, timeout=30)
        print(f"Response status: {response.status_code}")
        
        if response.status_code == 202:
            # Asynchronous processing - poll for results
            result = response.json()
            print(f"HERE API Async Response: {result}")
            
            matrix_id = result.get("matrixId")
            if matrix_id:
                print(f"Matrix ID: {matrix_id}")
                
                # Poll for completion with exponential backoff
                import time
                max_attempts = 20
                base_delay = 1
                
                for attempt in range(max_attempts):
                    try:
                        # Check status using the correct endpoint
                        status_url = f"https://matrix.router.hereapi.com/v8/matrix/{matrix_id}/status"
                        status_params = {"apiKey": HERE_API_KEY}
                        status_response = requests.get(status_url, params=status_params, timeout=30)
                        print(f"Status check {attempt + 1}: {status_response.status_code}")
                        
                        if status_response.status_code == 303:
                            # Matrix completed - redirect to result
                            result_url = status_response.headers.get('Location')
                            if result_url:
                                # Get the result with proper headers
                                result_headers = {"Accept-Encoding": "gzip"}
                                result_response = requests.get(result_url, headers=result_headers, timeout=30)
                                print(f"Result response: {result_response.status_code}")
                                
                                if result_response.status_code == 200:
                                    result_data = result_response.json()
                                    if "matrix" in result_data and "travelTimes" in result_data["matrix"]:
                                        flat_times = result_data["matrix"]["travelTimes"]
                                        num_origins = result_data["matrix"]["numOrigins"]
                                        num_destinations = result_data["matrix"]["numDestinations"]
                                        
                                        # Convert flat array to 2D matrix
                                        times = []
                                        distances = []
                                        
                                        for i in range(num_origins):
                                            time_row = []
                                            dist_row = []
                                            for j in range(num_destinations):
                                                idx = i * num_destinations + j
                                                time_row.append(flat_times[idx])
                                                if "distances" in result_data["matrix"]:
                                                    flat_distances = result_data["matrix"]["distances"]
                                                    dist_row.append(flat_distances[idx])
                                                else:
                                                    dist_row.append(0)  # Fallback
                                            times.append(time_row)
                                            distances.append(dist_row)
                                        
                                        print(f"Successfully extracted travel times matrix: {num_origins}x{num_destinations}")
                                        print(f"Sample travel times: {flat_times[:min(9, len(flat_times))]}")
                                        if "distances" in result_data["matrix"]:
                                            flat_distances = result_data["matrix"]["distances"]
                                            print(f"Sample distances: {flat_distances[:min(9, len(flat_distances))]}")
                                            print(f"Distance matrix shape: {len(distances)}x{len(distances[0]) if distances else 0}")
                                            print(f"Full distance matrix: {distances}")
                                        else:
                                            print("WARNING: No distances in HERE API response!")
                                        return times, distances
                                    else:
                                        raise HTTPException(status_code=500, detail="No travel times in result")
                                else:
                                    raise HTTPException(status_code=500, detail=f"Failed to get result: {result_response.status_code}")
                            else:
                                raise HTTPException(status_code=500, detail="No result URL in redirect")
                        
                        elif status_response.status_code == 200:
                            status_result = status_response.json()
                            print(f"Status result: {status_result}")
                            
                            status = status_result.get("status", "").lower()
                            
                            if status in ["inprogress", "in_progress", "processing"]:
                                # Still processing, wait with exponential backoff
                                delay = base_delay * (2 ** min(attempt, 5))  # Cap at 32 seconds
                                print(f"Matrix still processing, waiting {delay} seconds...")
                                time.sleep(delay)
                                continue
                            else:
                                print(f"Unexpected status: {status}")
                                time.sleep(2)
                                continue
                                
                        elif status_response.status_code == 404:
                            raise HTTPException(status_code=500, detail="Matrix calculation not found or expired")
                        else:
                            print(f"Status check failed with code {status_response.status_code}: {status_response.text}")
                            time.sleep(2)
                            continue
                            
                    except requests.exceptions.RequestException as e:
                        print(f"Request error during status check: {e}")
                        time.sleep(2)
                        continue
                
                raise HTTPException(status_code=500, detail="Matrix calculation timeout after maximum attempts")
            else:
                raise HTTPException(status_code=500, detail="No matrix ID in async response")
        
        elif response.status_code == 200:
            # Synchronous response
            result = response.json()
            print(f"HERE API Response: {result}")
            
            if "matrix" in result and "travelTimes" in result["matrix"]:
                flat_times = result["matrix"]["travelTimes"]
                num_origins = result["matrix"]["numOrigins"]
                num_destinations = result["matrix"]["numDestinations"]
                
                # Convert flat array to 2D matrix
                # k = num_destinations * i + j, so times[i][j] = flat_times[i * num_destinations + j]
                times = []
                distances = []
                
                for i in range(num_origins):
                    time_row = []
                    dist_row = []
                    for j in range(num_destinations):
                        idx = i * num_destinations + j
                        time_row.append(flat_times[idx])
                        if "distances" in result["matrix"]:
                            flat_distances = result["matrix"]["distances"]
                            dist_row.append(flat_distances[idx])
                        else:
                            dist_row.append(0)  # Fallback
                    times.append(time_row)
                    distances.append(dist_row)
                
                print(f"Successfully extracted travel times matrix: {num_origins}x{num_destinations}")
                print(f"Sample travel times: {flat_times[:min(9, len(flat_times))]}")
                if "distances" in result["matrix"]:
                    flat_distances = result["matrix"]["distances"]
                    print(f"Sample distances: {flat_distances[:min(9, len(flat_distances))]}")
                    print(f"Distance matrix shape: {len(distances)}x{len(distances[0]) if distances else 0}")
                    print(f"Full distance matrix: {distances}")
                else:
                    print("WARNING: No distances in HERE API response!")
                return times, distances
            else:
                print(f"No travel times in response: {result}")
                raise HTTPException(status_code=500, detail="Invalid response from HERE API")
        else:
            print(f"HERE API Error Response: {response.text}")
            raise HTTPException(status_code=500, detail=f"HERE API error: {response.status_code} - {response.text}")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"HERE API distance matrix failed: {str(e)}")

def solve_routing_with_pairs(time_matrix: List[List[float]], distance_matrix: List[List[float]], pairs: List[Tuple[int, int]], num_vehicles: int = 1, stop_time: int = 5, time_window: dict = None):
    """Solve VRP with pickup-delivery pairs using OR-Tools"""
    num_locations = len(distance_matrix)
    depot = 0
    
    manager = pywrapcp.RoutingIndexManager(num_locations, num_vehicles, depot)
    routing = pywrapcp.RoutingModel(manager)
    
    def time_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return time_matrix[from_node][to_node]
    
    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return distance_matrix[from_node][to_node]
    
    # Use time for optimization (cost)
    time_callback_index = routing.RegisterTransitCallback(time_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(time_callback_index)
    
    # Register distance callback for reporting
    distance_callback_index = routing.RegisterTransitCallback(distance_callback)
    
    # Add Distance dimension for reporting actual distances
    distance_dimension_name = 'Distance'
    routing.AddDimension(
        distance_callback_index,
        0,  # no slack
        30000000,  # vehicle maximum travel distance (30,000 km in meters)
        True,  # start cumul to zero
        distance_dimension_name)
    distance_dimension = routing.GetDimensionOrDie(distance_dimension_name)
    
    # Add Time dimension for optimization and time window constraints
    time_dimension_name = 'Time'
    routing.AddDimension(
        time_callback_index,
        0,  # no slack
        86400,  # 24 hours in seconds
        True,  # force start cumul to zero - this is the key fix!
        time_dimension_name)
    time_dimension = routing.GetDimensionOrDie(time_dimension_name)
    time_dimension.SetGlobalSpanCostCoefficient(100)  # Minimize total time
    
    # Add time window constraints if provided
    if time_window:
        import datetime
        start_time_str = time_window.get("start", "09:00")
        end_time_str = time_window.get("end", "17:00")
        
        # Convert time strings to seconds from midnight
        start_seconds = datetime.datetime.strptime(start_time_str, "%H:%M").time()
        start_seconds = start_seconds.hour * 3600 + start_seconds.minute * 60
        
        end_seconds = datetime.datetime.strptime(end_time_str, "%H:%M").time()
        end_seconds = end_seconds.hour * 3600 + end_seconds.minute * 60
        
        # Calculate the time window duration
        time_window_duration = end_seconds - start_seconds
        
        # For multiple pairs, use more relaxed time constraints to avoid infinite loops
        if len(pairs) > 1:
            print(f"Using relaxed time constraints for {len(pairs)} pairs")
            # More relaxed time window - allow 25% buffer
            relaxed_duration = int(time_window_duration * 1.25)
            for vehicle_id in range(num_vehicles):
                start_index = routing.Start(vehicle_id)
                end_index = routing.End(vehicle_id)
                time_dimension.CumulVar(start_index).SetRange(0, 0)
                time_dimension.CumulVar(end_index).SetRange(0, relaxed_duration)
        else:
            print(f"Using strict time constraints for single pair")
            # Strict time window for single pair
            for vehicle_id in range(num_vehicles):
                start_index = routing.Start(vehicle_id)
                end_index = routing.End(vehicle_id)
                time_dimension.CumulVar(start_index).SetRange(0, 0)
                time_dimension.CumulVar(end_index).SetRange(0, time_window_duration)
    
    # Add capacity dimension for pickup-delivery constraints
    def capacity_callback(from_index, to_index):
        """Capacity callback: pickups add +1, deliveries add -1"""
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        
        # Check if 'to_node' is a pickup or delivery
        capacity_change = 0
        for pickup_idx, delivery_idx in pairs:
            if to_node == pickup_idx:
                capacity_change = 1  # Pickup adds 1 unit
                break
            elif to_node == delivery_idx:
                capacity_change = -1  # Delivery removes 1 unit
                break
        
        return capacity_change
    
    capacity_callback_index = routing.RegisterTransitCallback(capacity_callback)
    capacity_dimension_name = 'Capacity'
    routing.AddDimension(
        capacity_callback_index,
        0,  # no slack
        num_locations,  # maximum capacity
        True,  # start cumul to zero
        capacity_dimension_name)
    capacity_dimension = routing.GetDimensionOrDie(capacity_dimension_name)
    
    # Add pickup and delivery constraints
    for pickup_idx, delivery_idx in pairs:
        pickup_index = manager.NodeToIndex(pickup_idx)
        delivery_index = manager.NodeToIndex(delivery_idx)
        
        # Same vehicle must handle pickup and delivery
        routing.AddPickupAndDelivery(pickup_index, delivery_index)
        
        # Pickup must come before delivery using time dimension
        routing.solver().Add(
            time_dimension.CumulVar(pickup_index) <= time_dimension.CumulVar(delivery_index)
        )
        
        print(f"Added pickup-delivery constraint: pickup at node {pickup_idx}, delivery at node {delivery_idx}")
    
    # Set search parameters based on problem complexity
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    
    # For multiple pairs, use simpler strategy to avoid infinite loops
    if len(pairs) > 1:
        print(f"Using simplified solver strategy for {len(pairs)} pickup-delivery pairs")
        search_parameters.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        search_parameters.local_search_metaheuristic = (
            routing_enums_pb2.LocalSearchMetaheuristic.GREEDY_DESCENT
        )
        search_parameters.time_limit.seconds = 15  # Shorter timeout for multiple pairs
        search_parameters.solution_limit = 1  # Stop after first solution
    else:
        print(f"Using advanced solver strategy for single pickup-delivery pair")
        search_parameters.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        search_parameters.local_search_metaheuristic = (
            routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        )
        search_parameters.time_limit.seconds = 30
        search_parameters.solution_limit = 1
    
    search_parameters.log_search = True  # Enable logging for debugging
    
    # Solve the problem with fallback strategy
    print(f"Starting OR-Tools solver with {num_vehicles} vehicles and {len(pairs)} pickup-delivery pairs")
    solution = routing.SolveWithParameters(search_parameters)
    
    # If no solution found and multiple pairs, try simpler approach
    if not solution and len(pairs) > 1:
        print(f"⚠️ Complex solver failed for {len(pairs)} pairs, trying simplified approach...")
        
        # Create a simpler routing model without complex constraints
        simple_routing = pywrapcp.RoutingModel(manager)
        
        # Use only distance callback (no time constraints)
        simple_routing.SetArcCostEvaluatorOfAllVehicles(distance_callback_index)
        
        # Add only basic pickup-delivery constraints (no time windows)
        for pickup_idx, delivery_idx in pairs:
            pickup_index = manager.NodeToIndex(pickup_idx)
            delivery_index = manager.NodeToIndex(delivery_idx)
            simple_routing.AddPickupAndDelivery(pickup_index, delivery_index)
            simple_routing.solver().Add(
                simple_routing.VehicleVar(pickup_index) == simple_routing.VehicleVar(delivery_index)
            )
        
        # Use very simple solver parameters
        simple_search_parameters = pywrapcp.DefaultRoutingSearchParameters()
        simple_search_parameters.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        simple_search_parameters.time_limit.seconds = 10
        simple_search_parameters.solution_limit = 1
        
        print("Trying simplified solver without time constraints...")
        solution = simple_routing.SolveWithParameters(simple_search_parameters)
        
        if solution:
            print(f"✅ Simplified solver found a solution!")
            # Use the simple routing model for solution extraction
            routing = simple_routing
        else:
            print(f"❌ Both complex and simplified solvers failed")
            return None
    elif solution:
        print(f"✅ OR-Tools found a solution!")
    else:
        print(f"❌ OR-Tools failed to find a solution")
        print(f"Number of locations: {num_locations}")
        print(f"Number of vehicles: {num_vehicles}")
        print(f"Number of pickup-delivery pairs: {len(pairs)}")
        return None
    
    if solution:
        routes = []
        total_distance = 0
        
        for vehicle_id in range(num_vehicles):
            route = []
            index = routing.Start(vehicle_id)
            route_distance = 0
            
            previous_node = None
            while not routing.IsEnd(index):
                node = manager.IndexToNode(index)
                time_value = solution.Value(time_dimension.CumulVar(index))
                
                # Calculate segment distance (distance from previous node)
                if previous_node is not None:
                    segment_distance = distance_matrix[previous_node][node]
                else:
                    segment_distance = 0  # First node (depot)
                
                # Determine location type based on actual pickup-delivery pairs
                location_type = "depot"
                if node == 0:
                    location_type = "depot"
                else:
                    # Check if this node is a pickup or delivery
                    for pickup_idx, delivery_idx in pairs:
                        if node == pickup_idx:
                            location_type = "pickup"
                            break
                        elif node == delivery_idx:
                            location_type = "delivery"
                            break
                
                route.append({
                    "node": node,
                    "time": time_value,
                    "distance": segment_distance,  # Use segment distance, not cumulative
                    "location_type": location_type
                })
                
                print(f"Vehicle {vehicle_id} - Node {node} ({location_type}): time={time_value}s, segment_distance={segment_distance}m")
                
                previous_node = node
                route_distance += segment_distance
                previous_index = index
                index = solution.Value(routing.NextVar(index))
            
            # Add the end depot
            node = manager.IndexToNode(index)
            time_value = solution.Value(time_dimension.CumulVar(index))
            
            # Calculate distance from last node to depot
            if previous_node is not None:
                segment_distance = distance_matrix[previous_node][node]
            else:
                segment_distance = 0
            
            route.append({
                "node": node,
                "time": time_value,
                "distance": segment_distance,
                "location_type": "depot"
            })
            
            print(f"Vehicle {vehicle_id} - Node {node} (depot): time={time_value}s, segment_distance={segment_distance}m")
            route_distance += segment_distance
            
            if route:
                # Use the calculated route_distance (sum of all segments)
                routes.append({
                    "vehicle": vehicle_id,
                    "route": route,
                    "distance": route_distance
                })
                total_distance += route_distance
                print(f"Vehicle {vehicle_id} total distance: {route_distance}m ({route_distance/1000:.2f}km)")
        
        return {
            "routes": routes,
            "total_distance": total_distance
        }
    
    return None

@app.get("/")
async def root():
    return {"message": "Route Optimizer API", "status": "running"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "here_api_configured": bool(HERE_API_KEY)}

@app.post("/optimize", response_model=OptimizationResponse)
async def optimize_routes(request: OptimizationRequest):
    try:
        print(f"=== OPTIMIZE REQUEST START ===")
        print(f"Request type: {type(request)}")
        print(f"Request data: {request}")
        
        # Validate request structure
        if not request.depot:
            raise HTTPException(status_code=400, detail="Depot is required")
        
        if not request.pairs:
            raise HTTPException(status_code=400, detail="At least one pickup-delivery pair is required")
        
        # Prepare coordinates with proper deduplication for optimal routing
        coords = [request.depot.coordinates]
        coord_to_index = {tuple(request.depot.coordinates): 0}  # Depot is always index 0
        current_index = 1
        
        # Track which coordinates map to which locations
        location_mapping = []
        
        for pair_idx, pair in enumerate(request.pairs):
            pickup_coord = tuple(pair.pickup.coordinates)
            delivery_coord = tuple(pair.delivery.coordinates)
            
            # Check if pickup is same as depot (within small tolerance for floating point)
            if abs(pickup_coord[0] - request.depot.coordinates[0]) < 0.0001 and abs(pickup_coord[1] - request.depot.coordinates[1]) < 0.0001:
                print(f"✅ Pickup {pair_idx + 1} is at depot location - no extra travel needed")
                pickup_index = 0  # Use depot index
            else:
                if pickup_coord in coord_to_index:
                    pickup_index = coord_to_index[pickup_coord]
                    print(f"⚠️ Pickup {pair_idx + 1} duplicates existing location at index {pickup_index}")
                else:
                    coords.append(list(pickup_coord))
                    pickup_index = current_index
                    coord_to_index[pickup_coord] = current_index
                    current_index += 1
            
            # Check if delivery is same as depot
            if abs(delivery_coord[0] - request.depot.coordinates[0]) < 0.0001 and abs(delivery_coord[1] - request.depot.coordinates[1]) < 0.0001:
                print(f"✅ Delivery {pair_idx + 1} is at depot location - no extra travel needed")
                delivery_index = 0  # Use depot index
            else:
                if delivery_coord in coord_to_index:
                    delivery_index = coord_to_index[delivery_coord]
                    print(f"⚠️ Delivery {pair_idx + 1} duplicates existing location at index {delivery_index}")
                else:
                    coords.append(list(delivery_coord))
                    delivery_index = current_index
                    coord_to_index[delivery_coord] = current_index
                    current_index += 1
            
            location_mapping.append({
                'pair_idx': pair_idx,
                'pickup_index': pickup_index,
                'delivery_index': delivery_index,
                'pickup_coord': pickup_coord,
                'delivery_coord': delivery_coord
            })
        
        print(f"Original coordinates: {len(request.pairs) * 2 + 1}")
        print(f"Deduplicated coordinates: {len(coords)}")
        print(f"Location mapping: {location_mapping}")
        print(f"Final coordinates: {coords}")
        print(f"Number of pairs: {len(request.pairs)}")
        
        # Get distance matrix with traffic-aware routing for the user's start time
        start_time = request.time_window.get("start", "09:00")
        print(f"Calling get_distance_matrix with {len(coords)} coordinates and start time: {start_time}")
        matrix_result = get_distance_matrix(coords, start_time)
        if not matrix_result:
            raise HTTPException(status_code=500, detail="Failed to get distance matrix")
        
        time_matrix, distance_matrix = matrix_result
        print(f"Time matrix received: {len(time_matrix)}x{len(time_matrix[0]) if time_matrix else 0}")
        print(f"Distance matrix received: {len(distance_matrix)}x{len(distance_matrix[0]) if distance_matrix else 0}")
        
        # Check for unrealistic distances (locations too far apart)
        max_distance = 0
        for i in range(len(distance_matrix)):
            for j in range(len(distance_matrix[i])):
                if distance_matrix[i][j] > max_distance:
                    max_distance = distance_matrix[i][j]
        
        print(f"Maximum distance between any two locations: {max_distance/1000:.2f} km")
        
        # If maximum distance is too large, warn the user
        if max_distance > 500000:  # 500 km
            raise HTTPException(
                status_code=400, 
                detail=f"🚫 Route optimization not possible: Locations are too far apart (max distance: {max_distance/1000:.1f} km). Please ensure all locations are in the same region for efficient routing."
            )
        
        # Create pickup-delivery pairs for OR-Tools using deduplicated mapping
        pairs = []
        for mapping in location_mapping:
            pickup_idx = mapping['pickup_index']
            delivery_idx = mapping['delivery_index']
            pairs.append((pickup_idx, delivery_idx))
            print(f"Pair {mapping['pair_idx'] + 1}: pickup at index {pickup_idx}, delivery at index {delivery_idx}")
        
        print(f"OR-Tools pairs: {pairs}")
        
        # Debug: Show which nodes correspond to which addresses
        print("=== LOCATION MAPPING DEBUG ===")
        for i, coord in enumerate(coords):
            if i == 0:
                print(f"Node {i}: Depot - {request.depot.address}")
            else:
                # Find which pickup/delivery this corresponds to
                for mapping in location_mapping:
                    if mapping['pickup_index'] == i:
                        pair_idx = mapping['pair_idx']
                        print(f"Node {i}: Pickup {pair_idx + 1} - {request.pairs[pair_idx].pickup.address}")
                        break
                    elif mapping['delivery_index'] == i:
                        pair_idx = mapping['pair_idx']
                        print(f"Node {i}: Delivery {pair_idx + 1} - {request.pairs[pair_idx].delivery.address}")
                        break
        print("=== END LOCATION MAPPING ===")
        
        # Solve routing with traffic-aware routing
        print(f"Using {request.num_vehicles} vehicles, stop time: {request.stop_time} minutes")
        routes = solve_routing_with_pairs(time_matrix, distance_matrix, pairs, request.num_vehicles, request.stop_time, request.time_window)
        
        if not routes:
            raise HTTPException(
                status_code=400, 
                detail="🚫 Route optimization not possible: No feasible solution found within the given constraints. Try reducing locations, increasing time window, or adding more vehicles."
            )
        
        # Format response
        vehicle_routes = []
        total_distance = routes.get("total_distance", 0)
        
        for route_data in routes.get("routes", []):
            vehicle_id = route_data["vehicle"]
            route = route_data["route"]
            route_distance = route_data["distance"]
            
            # Convert start time to seconds from midnight for calculations
            import datetime
            start_time_str = request.time_window.get("start", "09:00")
            start_time_obj = datetime.datetime.strptime(start_time_str, "%H:%M").time()
            start_seconds = start_time_obj.hour * 3600 + start_time_obj.minute * 60
            
            stops = []
            for stop in route:
                node_index = stop["node"]
                
                # Get address and coordinates from the deduplicated coordinate list
                if node_index < len(coords):
                    coordinates = coords[node_index]
                    
                    # Find the original address for this coordinate
                    if node_index == 0:  # Depot
                        address = request.depot.address
                    else:
                        # Find which pickup/delivery this coordinate belongs to
                        address = "Unknown Location"
                        for mapping in location_mapping:
                            if mapping['pickup_index'] == node_index:
                                pair_idx = mapping['pair_idx']
                                address = request.pairs[pair_idx].pickup.address
                                break
                            elif mapping['delivery_index'] == node_index:
                                pair_idx = mapping['pair_idx']
                                address = request.pairs[pair_idx].delivery.address
                                break
                else:
                    address = "Invalid Location"
                    coordinates = [0, 0]
                
                # Convert OR-Tools time to actual clock time
                # OR-Tools time is cumulative from start, so add to user's start time
                actual_arrival_seconds = start_seconds + stop["time"]
                
                # Handle day overflow (if route goes past midnight)
                if actual_arrival_seconds >= 86400:  # 24 hours in seconds
                    actual_arrival_seconds -= 86400
                
                # Format time for debugging
                arrival_hours = actual_arrival_seconds // 3600
                arrival_minutes = (actual_arrival_seconds % 3600) // 60
                arrival_time_str = f"{arrival_hours:02d}:{arrival_minutes:02d}"
                
                print(f"Stop {stop['node']} ({stop['location_type']}): OR-Tools time={stop['time']}s, Start time={start_time_str} ({start_seconds}s), Actual arrival={arrival_time_str} ({actual_arrival_seconds}s)")
                
                stops.append(RouteStop(
                    node=stop["node"],
                    arrival_time=actual_arrival_seconds,  # Actual clock time in seconds from midnight
                    location_type=stop["location_type"],
                    address=address,
                    coordinates=coordinates  # Add coordinates for frontend
                ))
            
            # Calculate total route duration (time from start to finish)
            if route_data["route"]:
                start_time = route_data["route"][0]["time"]  # First stop time
                end_time = route_data["route"][-1]["time"]   # Last stop time
                route_duration = end_time - start_time
            else:
                route_duration = 0
            
            vehicle_routes.append(VehicleRoute(
                vehicle_id=vehicle_id,
                total_time=route_duration,  # Use route duration, not cumulative time
                stops=stops
            ))
            
            print(f"Vehicle {vehicle_id} route duration: {route_duration}s ({route_duration/60:.2f} minutes)")
        
        # Total time is the sum of all route durations
        total_time = sum((route_data["route"][-1]["time"] - route_data["route"][0]["time"]) for route_data in routes.get("routes", []) if route_data["route"] and len(route_data["route"]) > 0)
        
        print(f"Final total distance: {total_distance}m ({total_distance/1000:.2f}km)")
        print(f"Final total time: {total_time}s ({total_time/60:.2f} minutes)")
        
        return OptimizationResponse(
            routes=vehicle_routes,
            total_distance=round(total_distance/1000, 2),  # Convert meters to kilometers
            total_time=round(total_time/60, 2)  # Convert seconds to minutes
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"=== UNHANDLED ERROR ===")
        print(f"Error type: {type(e)}")
        print(f"Error message: {str(e)}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Optimization failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
