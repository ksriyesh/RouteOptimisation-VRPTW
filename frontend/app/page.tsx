'use client'

import { useState } from 'react'
import { MapPin, Plus, Trash2, Navigation } from 'lucide-react'
import AddressAutocomplete from './components/AddressAutocomplete'
import RouteMap from './components/RouteMap'
import { optimizeRoutes } from './lib/api'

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

export default function Home() {
  const [depot, setDepot] = useState<Location | null>(null)
  const [pairs, setPairs] = useState<PickupDeliveryPair[]>([])
  const [optimizedRoutes, setOptimizedRoutes] = useState<any>(null)
  const [isOptimizing, setIsOptimizing] = useState(false)
  const [optimizationError, setOptimizationError] = useState<string | null>(null)
  const [numVehicles, setNumVehicles] = useState(1)
  const [startTime, setStartTime] = useState('09:00')
  const [endTime, setEndTime] = useState('17:00')
  const [stopTime, setStopTime] = useState(5) // minutes at each stop

  const addPair = () => {
    const newPair: PickupDeliveryPair = {
      id: Date.now().toString(),
      pickup: { id: '', address: '', coordinates: [0, 0] },
      delivery: { id: '', address: '', coordinates: [0, 0] }
    }
    setPairs([...pairs, newPair])
  }

  const removePair = (id: string) => {
    setPairs(pairs.filter(pair => pair.id !== id))
  }

  const updatePairLocation = (pairId: string, type: 'pickup' | 'delivery', location: Location) => {
    setPairs(pairs.map(pair => 
      pair.id === pairId 
        ? { ...pair, [type]: location }
        : pair
    ))
  }

  // Helper function to format time in seconds to HH:MM format
  const formatTime = (secondsFromMidnight: number) => {
    const hours = Math.floor(secondsFromMidnight / 3600)
    const minutes = Math.floor((secondsFromMidnight % 3600) / 60)
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}`
  }

  const handleOptimize = async () => {
    if (!depot) {
      setOptimizationError('Depot address is required.')
      return
    }

    const validPairs = pairs.filter(p => p.pickup.address && p.delivery.address)
    if (validPairs.length === 0) {
      setOptimizationError('At least one valid pickup-delivery pair is required.')
      return
    }
    
    setIsOptimizing(true)
    setOptimizationError(null)
    setOptimizedRoutes(null)
    
    try {
      console.log('Sending optimization request:', {
        depot,
        pairs: validPairs,
        numVehicles,
        timeWindow: { start: startTime, end: endTime },
        stopTime
      })
      
      const routes = await optimizeRoutes({
        depot,
        pairs: validPairs,
        numVehicles,
        timeWindow: { start: startTime, end: endTime },
        stopTime
      })
      
      console.log('Received optimization response:', routes)
      setOptimizedRoutes(routes)
      setOptimizationError(null)
    } catch (error: any) {
      console.error('Optimization failed:', error)
      console.error('Error response:', error?.response?.data)
      
      // Extract error message from API response
      let errorMessage = 'Optimization failed. Please try again.'
      
      if (error?.response?.data?.detail) {
        errorMessage = error.response.data.detail
      } else if (error?.message) {
        errorMessage = error.message
      }
      
      console.log('Setting error message:', errorMessage)
      setOptimizationError(errorMessage)
      setOptimizedRoutes(null)
    } finally {
      setIsOptimizing(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto p-6">
        <header className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900 flex items-center gap-2">
            <Navigation className="h-8 w-8 text-blue-600" />
            Route Optimizer
          </h1>
          <p className="text-gray-600 mt-2">
            Optimize delivery routes with real-time HERE API integration
          </p>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          {/* Input Panel */}
          <div className="space-y-6">
            <div className="bg-white rounded-lg shadow-sm border p-6">
              <h2 className="text-xl font-semibold mb-4 flex items-center gap-2">
                <MapPin className="h-5 w-5 text-blue-600" />
                Route Setup
              </h2>

              {/* Depot */}
              <div className="mb-6">
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Depot Address
                </label>
                <AddressAutocomplete
                  placeholder="Enter depot address..."
                  onLocationSelect={(location) => setDepot(location)}
                  value={depot?.address || ''}
                />
                {depot && (
                  <div className="mt-2 text-sm text-green-600">
                    ✓ {depot.address}
                  </div>
                )}
              </div>

              {/* Pickup-Delivery Pairs */}
              <div>
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-medium">Pickup-Delivery Pairs</h3>
                  <button
                    onClick={addPair}
                    className="flex items-center gap-2 px-3 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 transition-colors"
                  >
                    <Plus className="h-4 w-4" />
                    Add Pair
                  </button>
                </div>

                <div className="space-y-4">
                  {pairs.map((pair, index) => (
                    <div key={pair.id} className="border rounded-lg p-4 bg-gray-50">
                      <div className="flex items-center justify-between mb-3">
                        <span className="font-medium">Pair {index + 1}</span>
                        <button
                          onClick={() => removePair(pair.id)}
                          className="text-red-600 hover:text-red-700"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                      
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="block text-xs font-medium text-gray-600 mb-1">
                            Pickup
                          </label>
                          <AddressAutocomplete
                            placeholder="Pickup address..."
                            onLocationSelect={(location) => 
                              updatePairLocation(pair.id, 'pickup', location)
                            }
                            value={pair.pickup.address || ''}
                          />
                        </div>
                        <div>
                          <label className="block text-xs font-medium text-gray-600 mb-1">
                            Delivery
                          </label>
                          <AddressAutocomplete
                            placeholder="Delivery address..."
                            onLocationSelect={(location) => 
                              updatePairLocation(pair.id, 'delivery', location)
                            }
                            value={pair.delivery.address || ''}
                          />
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Vehicle and Time Settings */}
              <div className="mt-6 space-y-4">
                <h3 className="text-lg font-medium">Route Settings</h3>
                
                {/* Number of Vehicles */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Number of Vehicles
                  </label>
                  <select
                    value={numVehicles}
                    onChange={(e) => setNumVehicles(parseInt(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    {[1, 2, 3, 4, 5].map(num => (
                      <option key={num} value={num}>{num} Vehicle{num > 1 ? 's' : ''}</option>
                    ))}
                  </select>
                </div>

                {/* Time Window */}
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Start Time
                    </label>
                    <input
                      type="time"
                      value={startTime}
                      onChange={(e) => setStartTime(e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      End Time
                    </label>
                    <input
                      type="time"
                      value={endTime}
                      onChange={(e) => setEndTime(e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                </div>

                {/* Stop Time */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Time at Each Stop (minutes)
                  </label>
                  <input
                    type="number"
                    min="0"
                    max="60"
                    value={stopTime}
                    onChange={(e) => setStopTime(parseInt(e.target.value) || 0)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                  <p className="text-xs text-gray-500 mt-1">
                    Time spent at each pickup/delivery location
                  </p>
                </div>
              </div>

              {/* Optimize Button */}
              <div className="mt-6">
                <button
                  onClick={handleOptimize}
                  disabled={!depot || pairs.length === 0 || isOptimizing}
                  className="w-full py-3 px-4 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
                >
                  {isOptimizing ? (
                    <>
                      <div className="animate-spin h-4 w-4 border-2 border-white border-t-transparent rounded-full" />
                      Optimizing...
                    </>
                  ) : (
                    <>
                      <Navigation className="h-4 w-4" />
                      Optimize Routes
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>

          {/* Map and Results */}
          <div className="bg-white rounded-lg shadow-sm border p-6">
            <h2 className="text-xl font-semibold mb-4">Route Map</h2>
            
            <div className="h-96 border rounded-lg overflow-hidden">
              <RouteMap
                depot={depot}
                pairs={pairs}
                optimizedRoutes={optimizedRoutes}
              />
            </div>

            {/* Error Display */}
            {console.log('Rendering error display, optimizationError:', optimizationError)}
            {optimizationError && (
              <div className="mt-4">
                <div className="p-4 bg-red-50 rounded-lg border border-red-200">
                  <div className="flex items-center">
                    <div className="flex-shrink-0">
                      <svg className="h-5 w-5 text-red-400" viewBox="0 0 20 20" fill="currentColor">
                        <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
                      </svg>
                    </div>
                    <div className="ml-3">
                      <h3 className="text-sm font-medium text-red-800">
                        Route Optimization Not Possible
                      </h3>
                      <div className="mt-2 text-sm text-red-700">
                        <p>{optimizationError}</p>
                      </div>
                      <div className="mt-3">
                        <div className="text-sm text-red-600">
                          <p><strong>Possible solutions:</strong></p>
                          <ul className="mt-1 list-disc list-inside space-y-1">
                            <li>Reduce the number of locations</li>
                            <li>Increase the time window (e.g., 08:00-20:00)</li>
                            <li>Add more vehicles</li>
                            <li>Ensure all locations are in the same region</li>
                          </ul>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {optimizedRoutes && (
              <div className="mt-4 space-y-4">
                <div className="p-4 bg-green-50 rounded-lg">
                  <h3 className="font-medium text-green-800 mb-2">
                    Optimization Complete!
                  </h3>
                  <div className="text-sm text-green-700">
                    <p>Total Distance: {optimizedRoutes.total_distance || optimizedRoutes.totalDistance} km</p>
                    <p>Total Time: {optimizedRoutes.total_time || optimizedRoutes.totalTime} minutes</p>
                  </div>
                </div>

                {/* Route Table */}
                <div className="space-y-4">
                  <h4 className="font-medium text-gray-900">Route Schedule</h4>
                  
                  {optimizedRoutes.routes?.map((route: any, vehicleIndex: number) => (
                    <div key={vehicleIndex} className="bg-white border rounded-lg overflow-hidden">
                      <div className="bg-blue-50 px-4 py-3 border-b">
                        <div className="flex items-center justify-between">
                          <h5 className="font-semibold text-blue-900">
                            Vehicle {route.vehicle_id + 1}
                          </h5>
                          <div className="flex gap-2">
                            <span className="bg-blue-100 text-blue-800 px-3 py-1 rounded-full text-sm font-medium">
                              {Math.round(route.total_time / 60)} min total
                            </span>
                            <span className="bg-green-100 text-green-800 px-3 py-1 rounded-full text-sm font-medium">
                              {route.stops?.length || 0} stops
                            </span>
                          </div>
                        </div>
                      </div>
                      
                      <div className="overflow-x-auto">
                        <table className="w-full">
                          <thead className="bg-gray-50">
                            <tr>
                              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                                Stop
                              </th>
                              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                                Type
                              </th>
                              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                                Address
                              </th>
                              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                                Arrival Time
                              </th>
                              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                                Status
                              </th>
                            </tr>
                          </thead>
                          <tbody className="bg-white divide-y divide-gray-200">
                            {route.stops?.map((stop: any, stopIndex: number) => (
                              <tr key={stopIndex} className={stopIndex % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                                <td className="px-4 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                                  {stopIndex + 1}
                                </td>
                                <td className="px-4 py-4 whitespace-nowrap">
                                  <div className="flex items-center gap-2">
                                    {stop.location_type === 'depot' && (
                                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-800">
                                        🏠 Depot
                                      </span>
                                    )}
                                    {stop.location_type === 'pickup' && (
                                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
                                        📦 Pickup
                                      </span>
                                    )}
                                    {stop.location_type === 'delivery' && (
                                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-800">
                                        🚚 Delivery
                                      </span>
                                    )}
                                  </div>
                                </td>
                                <td className="px-4 py-4 text-sm text-gray-900 max-w-xs">
                                  <div className="truncate" title={stop.address}>
                                    {stop.address}
                                  </div>
                                </td>
                                <td className="px-4 py-4 whitespace-nowrap text-sm text-gray-900">
                                  <div className="font-mono font-medium">
                                    {formatTime(stop.arrival_time)}
                                  </div>
                                </td>
                                <td className="px-4 py-4 whitespace-nowrap">
                                  {stopIndex === 0 && (
                                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-yellow-100 text-yellow-800">
                                      Start
                                    </span>
                                  )}
                                  {stopIndex === route.stops.length - 1 && (
                                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-purple-100 text-purple-800">
                                      End
                                    </span>
                                  )}
                                  {stopIndex > 0 && stopIndex < route.stops.length - 1 && (
                                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-800">
                                      Transit
                                    </span>
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
