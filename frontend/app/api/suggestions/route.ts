import { NextRequest, NextResponse } from 'next/server'

export async function GET(request: NextRequest) {
  const searchParams = request.nextUrl.searchParams
  const query = searchParams.get('q')

  if (!query || query.length < 3) {
    return NextResponse.json({ suggestions: [] })
  }

  const hereApiKey = process.env.HERE_API_KEY
  if (!hereApiKey) {
    return NextResponse.json({ error: 'HERE API key not configured' }, { status: 500 })
  }

  try {
    const url = `https://geocode.search.hereapi.com/v1/geocode`
    const params = new URLSearchParams({
      q: query,
      apiKey: hereApiKey,
      limit: '5',
      at: '19.0760,72.8777', // Center on Mumbai, India
      in: 'countryCode:IND', // Limit to India
    })

    const response = await fetch(`${url}?${params}`)
    const data = await response.json()

    if (!response.ok) {
      console.error('HERE API Error:', response.status, data)
      return NextResponse.json({ suggestions: [] })
    }

    const suggestions = data.items?.map((item: any, index: number) => ({
      id: item.id || `geocode-${index}`,
      title: item.title,
      address: item.address,
      position: item.position,
      category: 'address'
    })) || []

    return NextResponse.json({ suggestions })
  } catch (error) {
    console.error('Error fetching HERE API suggestions:', error)
    return NextResponse.json({ error: 'Failed to fetch suggestions' }, { status: 500 })
  }
}
