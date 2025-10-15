'use client'

import { useEffect, useRef, useState } from 'react'
import dynamic from 'next/dynamic'

// Dynamically import map components to avoid SSR issues
const MapContainer = dynamic(() => import('react-leaflet').then(mod => mod.MapContainer), { ssr: false })
const TileLayer = dynamic(() => import('react-leaflet').then(mod => mod.TileLayer), { ssr: false })
const Marker = dynamic(() => import('react-leaflet').then(mod => mod.Marker), { ssr: false })
const Popup = dynamic(() => import('react-leaflet').then(mod => mod.Popup), { ssr: false })
const Polyline = dynamic(() => import('react-leaflet').then(mod => mod.Polyline), { ssr: false })

interface Location {
  id: string
  address: string
  coordinates: [number, number]
}

interface PickupDeliveryPair {
  id: string
  pickup: Location
  delivery: Location
}

interface RouteMapProps {
  depot: Location | null
  pairs: PickupDeliveryPair[]
  optimizedRoutes: any
}

// Icons will be created dynamically when component mounts

export default function RouteMap({ depot, pairs, optimizedRoutes }: RouteMapProps) {
  const [isClient, setIsClient] = useState(false)
  const [icons, setIcons] = useState<any>(null)
  const mapRef = useRef<any>(null)

  useEffect(() => {
    const initMap = async () => {
      setIsClient(true)
      
      // Dynamically import Leaflet and create icons
      const L = await import('leaflet')
      
      // Fix for default markers in Next.js
      delete (L.Icon.Default.prototype as any)._getIconUrl
      L.Icon.Default.mergeOptions({
        iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png',
        iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png',
        shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png',
      })

      const depotIcon = new L.Icon({
        iconUrl: 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjQiIGhlaWdodD0iMjQiIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHBhdGggZD0iTTEyIDJMMTMuMDkgOC4yNkwyMCA5TDEzLjA5IDE1Ljc0TDEyIDIyTDEwLjkxIDE1Ljc0TDQgOUwxMC45MSA4LjI2TDEyIDJaIiBmaWxsPSIjMTBiOTgxIi8+Cjwvc3ZnPgo=',
        iconSize: [24, 24],
        iconAnchor: [12, 12],
        popupAnchor: [0, -12],
      })

      const pickupIcon = new L.Icon({
        iconUrl: 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjQiIGhlaWdodD0iMjQiIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHBhdGggZD0iTTEyIDJMMTMuMDkgOC4yNkwyMCA5TDEzLjA5IDE1Ljc0TDEyIDIyTDEwLjkxIDE1Ljc0TDQgOUwxMC45MSA4LjI2TDEyIDJaIiBmaWxsPSIjMzMzY2ZmIi8+Cjwvc3ZnPgo=',
        iconSize: [24, 24],
        iconAnchor: [12, 12],
        popupAnchor: [0, -12],
      })

      const deliveryIcon = new L.Icon({
        iconUrl: 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjQiIGhlaWdodD0iMjQiIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHBhdGggZD0iTTEyIDJMMTMuMDkgOC4yNkwyMCA5TDEzLjA5IDE1Ljc0TDEyIDIyTDEwLjkxIDE1Ljc0TDQgOUwxMC45MSA4LjI2TDEyIDJaIiBmaWxsPSIjZGY0NDQ0Ii8+Cjwvc3ZnPgo=',
        iconSize: [24, 24],
        iconAnchor: [12, 12],
        popupAnchor: [0, -12],
      })

      setIcons({ depotIcon, pickupIcon, deliveryIcon })
    }

    initMap()
  }, [])

  // Get center point for map - calculate center of all locations
  const getCenter = (): [number, number] => {
    const allCoords = getAllCoordinates()
    if (allCoords.length === 0) {
      return [17.3850, 78.4867] // Hyderabad default
    }
    
    // Calculate center of all coordinates
    const avgLat = allCoords.reduce((sum, coord) => sum + coord[0], 0) / allCoords.length
    const avgLng = allCoords.reduce((sum, coord) => sum + coord[1], 0) / allCoords.length
    
    return [avgLat, avgLng]
  }

  // Get all coordinates for bounds
  const getAllCoordinates = (): [number, number][] => {
    const coords: [number, number][] = []
    if (depot) coords.push([depot.coordinates[1], depot.coordinates[0]])
    pairs.forEach(pair => {
      if (pair.pickup.address) coords.push([pair.pickup.coordinates[1], pair.pickup.coordinates[0]])
      if (pair.delivery.address) coords.push([pair.delivery.coordinates[1], pair.delivery.coordinates[0]])
    })
    return coords
  }

  useEffect(() => {
    // Fit map bounds to show all locations when map is ready
    if (isClient && icons && mapRef.current) {
      const allCoords = getAllCoordinates()
      if (allCoords.length > 0) {
        import('leaflet').then((L) => {
          const bounds = L.latLngBounds(allCoords)
          mapRef.current.fitBounds(bounds, { padding: [20, 20] })
        })
      }
    }
  }, [depot, pairs, optimizedRoutes, isClient, icons])

  const routeColors = [
    '#3b82f6', '#ef4444', '#10b981', '#f59e0b', '#8b5cf6'
  ]

  if (!isClient || !icons) {
    return (
      <div className="flex items-center justify-center h-full bg-gray-100">
        <div className="text-gray-500">Loading map...</div>
      </div>
    )
  }

  return (
    <MapContainer
      ref={mapRef}
      center={getCenter()}
      zoom={13}
      style={{ height: '100%', width: '100%' }}
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
      />

      {/* Depot Marker */}
      {depot && (
        <Marker position={[depot.coordinates[1], depot.coordinates[0]]} icon={icons.depotIcon}>
          <Popup>
            <div className="font-medium">🏠 Depot</div>
            <div className="text-sm text-gray-600">{depot.address}</div>
          </Popup>
        </Marker>
      )}

      {/* Pickup and Delivery Markers */}
      {pairs.map((pair, index) => (
        <div key={pair.id}>
          {pair.pickup.address && (
            <Marker position={[pair.pickup.coordinates[1], pair.pickup.coordinates[0]]} icon={icons.pickupIcon}>
              <Popup>
                <div className="font-medium">📦 Pickup {index + 1}</div>
                <div className="text-sm text-gray-600">{pair.pickup.address}</div>
              </Popup>
            </Marker>
          )}
          {pair.delivery.address && (
            <Marker position={[pair.delivery.coordinates[1], pair.delivery.coordinates[0]]} icon={icons.deliveryIcon}>
              <Popup>
                <div className="font-medium">🚚 Delivery {index + 1}</div>
                <div className="text-sm text-gray-600">{pair.delivery.address}</div>
              </Popup>
            </Marker>
          )}
        </div>
      ))}

      {/* Optimized Routes */}
      {optimizedRoutes && optimizedRoutes.routes && (
        <>
          {console.log('RouteMap - optimizedRoutes:', optimizedRoutes)}
          {optimizedRoutes.routes.map((routeData: any, vehicleIndex: number) => {
            console.log(`RouteMap - Vehicle ${vehicleIndex}:`, routeData)
            // Handle the VehicleRoute structure: { vehicle_id, total_time, stops }
            const route = routeData.stops || routeData.route || routeData
            
            console.log(`RouteMap - Route for vehicle ${vehicleIndex}:`, route)
            console.log(`RouteMap - Route length: ${route?.length}`)
            
            if (!route || !Array.isArray(route) || route.length === 0) {
              console.log(`RouteMap - No valid route for vehicle ${vehicleIndex}`)
              return null
            }
            
            const routeCoords: [number, number][] = route.map((stop: any) => {
              // Use coordinates from backend response if available
              if (stop.coordinates) {
                // Backend sends [lng, lat], Leaflet expects [lat, lng]
                console.log(`Converting coordinates for stop ${stop.node}: [${stop.coordinates[0]}, ${stop.coordinates[1]}] -> [${stop.coordinates[1]}, ${stop.coordinates[0]}]`)
                return [stop.coordinates[1], stop.coordinates[0]]
              }
              
              // Fallback to depot coordinates for depot node
              if (stop.node === 0) return [depot!.coordinates[1], depot!.coordinates[0]]
              
              // Find the corresponding pickup or delivery coordinate
              const pairIndex = Math.floor((stop.node - 1) / 2)
              const isDelivery = stop.node > pairs.length
              
              if (isDelivery) {
                return pairs[pairIndex]?.delivery ? [pairs[pairIndex].delivery.coordinates[1], pairs[pairIndex].delivery.coordinates[0]] : [0, 0]
              } else {
                return pairs[pairIndex]?.pickup ? [pairs[pairIndex].pickup.coordinates[1], pairs[pairIndex].pickup.coordinates[0]] : [0, 0]
              }
            }).filter((coord: [number, number]) => coord[0] !== 0 && coord[1] !== 0)
            
            console.log(`Route coordinates for vehicle ${vehicleIndex}:`, routeCoords)

            if (routeCoords.length < 2) {
              console.log(`Route ${vehicleIndex} has insufficient coordinates: ${routeCoords.length}`)
              return null
            }

            return (
              <Polyline
                key={`route-${vehicleIndex}`}
                positions={routeCoords}
                color={routeColors[vehicleIndex % routeColors.length]}
                weight={5}
                opacity={0.8}
                dashArray="5, 5"
              />
            )
          })}
        </>
      )}
    </MapContainer>
  )
}
