defmodule Awardflights.EurobonusHALiveFareCandidateTest do
  @moduledoc """
  Offline contract for the 11 210-point TRD -> ALC fare.
  The fake response is a synthetic analogue of the user's booking screenshot,
  NOT a recording or verified live SAS response.
  """
  use ExUnit.Case, async: false

  alias Awardflights.SasOffersApi

  setup do
    on_exit(fn ->
      Application.delete_env(:awardflights, :sas_offers_executor)
    end)
    :ok
  end

  test "offers API extracts 11 210 p as an exact returned amount alongside a fixed 15 000 p fare" do
    payload = %{
      "outboundFlights" => %{
        "F1" => %{
          "origin" => %{"code" => "TRD"},
          "destination" => %{"code" => "ALC"},
          "segments" => [
            %{
              "flightNumber" => "341",
              "departureAirport" => %{"code" => "TRD"},
              "arrivalAirport" => %{"code" => "OSL"},
              "marketingCarrier" => %{"code" => "SK", "name" => "SAS"}
            },
            %{
              "flightNumber" => "4675",
              "departureAirport" => %{"code" => "OSL"},
              "arrivalAirport" => %{"code" => "ALC"},
              "marketingCarrier" => %{"code" => "SK", "name" => "SAS"}
            }
          ],
          "cabins" => %{
            "ECONOMY" => %{
              "LIGHT" => %{
                "products" => %{
                  "Y_1" => %{
                    "price" => %{"points" => 11210, "basePrice" => 0},
                    "fares" => [%{"bookingClass" => "Y", "avlSeats" => 2}]
                  }
                }
              },
              "BONUS" => %{
                "products" => %{
                  "X_1" => %{
                    "price" => %{"points" => 15000, "basePrice" => 0},
                    "fares" => [%{"bookingClass" => "X", "avlSeats" => 1}]
                  }
                }
              },
              "CASH_POINTS" => %{
                "products" => %{
                  "M_1" => %{
                    "price" => %{"points" => 5000, "basePrice" => 449},
                    "fares" => [%{"bookingClass" => "M", "avlSeats" => 3}]
                  }
                }
              }
            }
          }
        }
      }
    }

    response = Jason.encode!(payload)
    Application.put_env(
      :awardflights, :sas_offers_executor,
      fn _args -> {response, 0} end
    )

    assert {:ok, flights} =
             SasOffersApi.search_flights("TRD", "ALC", "2027-05-25", "dummy", "")

    assert length(flights) == 2
    assert Enum.any?(flights, &(&1.points == 11210 and &1.booking_class == "Y"))
    assert Enum.any?(flights, &(&1.points == 15000 and &1.booking_class == "X"))
    refute Enum.any?(flights, &(&1.points == 5000))

    variable = Enum.find(flights, &(&1.points == 11210))
    assert variable.departure == "TRD"
    assert variable.arrival == "ALC"
    assert variable.date == "2027-05-25"
    assert variable.available_tickets == 2
    assert Enum.map(variable.segments, & &1.flight_number) == ["SK341", "SK4675"]
    assert Enum.map(variable.stops, & &1.airport) == ["OSL"]

    # This is a known limitation: SasOffersApi flattens product types.
    # It does not preserve the "LIGHT" vs "BONUS" label.
    refute Map.has_key?(variable, :fare_family)
    refute Map.has_key?(variable, :fare_kind)
  end
end
