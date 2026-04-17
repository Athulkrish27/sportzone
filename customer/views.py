from django.utils import timezone
from django.shortcuts import render,get_object_or_404
from turfowner.models import turf_table
from booking.models import BookingSlotTable as  BookingSlot,UserBookingTable
from django.contrib.auth.decorators import login_required


# Create your views here.
@login_required(login_url='userlogin')
def userhome(request):
    
    latest_turfs = turf_table.objects.all().order_by('-id')[:3]

    return render(request,'index.html',{'latest_turfs':latest_turfs})

@login_required(login_url='userlogin')
def viewturflist(request):
    turfs = turf_table.objects.all()
    return render(request, 'viewturflist.html', {'turfs': turfs})

@login_required(login_url='userlogin')
def searchturf(request):
   
    if 'query' in request.GET:
        q=request.GET['query']
        res=turf_table.objects.filter(name__icontains=q) | turf_table.objects.filter(location__icontains=q) 
   
        if res is not None:
            context={
                'turfs':res,
                    }
        else:
            context={
            'turfs':res,
                }  
        return render(request,'viewturflist.html',context)
    


@login_required

def available_slots(request, turf_id):
    turf = get_object_or_404(turf_table, id=turf_id)
    current_time = timezone.now().time()  # Get current time

    try:
        # Get the booking slot for the turf if not expired
        booking_slot = BookingSlot.objects.filter(turf=turf, expired=False).first()
        
        if booking_slot and booking_slot.slots:
            all_booked = all(slot['status'] != 'available' for slot in booking_slot.slots)  # True if no slot is available
            all_slots_unavailable = not any(slot['status'] == 'available' for slot in booking_slot.slots)
              # True if all unavailable
        else:
            all_booked = True
            all_slots_unavailable = True

        if(all_slots_unavailable):

            turf.slots=False
            turf.save()  
           
    
            
        context = {
            'turf': turf,
            'booking_slot': booking_slot,
            'slots': booking_slot.slots if booking_slot else None,  # Pass slots or None
            'current_time': current_time,
            'all_slots_unavailable': all_slots_unavailable,  # Flag for no available slots
            'all_booked': all_booked,  # Flag for all slots booked
        }
    except BookingSlot.DoesNotExist:
        context = {
            'turf': turf,
            'slots': None, 
            'all_slots_unavailable': True,  # Set the flag to True if no slots exist
            'all_booked': True,  # If no slots exist, assume all are booked
        }

    return render(request, 'turfdetails.html', context)


from django.http import HttpResponse


def download_ticket(request, booking_id):
    try:
        booking = UserBookingTable.objects.get(id=booking_id, customer=request.user)
    except UserBookingTable.DoesNotExist:
        return HttpResponse("Booking not found", status=404)
    except Exception as e:
        return HttpResponse(f"Error: {e}", status=500)

    turf = booking.turfname
    customer_name = booking.name or booking.customer.get_full_name() or booking.customer.username
    slot_lines = []

    for slot in booking.slots or []:
        start_time = slot.get('start_time', 'N/A')
        end_time = slot.get('end_time', 'N/A')
        slot_lines.append(f"{start_time} - {end_time}")

    ticket_lines = [
        "SPORT ZONE BOOKING TICKET",
        "=========================",
        f"Booking ID      : {booking.id}",
        f"Customer        : {customer_name}",
        f"Turf            : {turf.name if turf else 'Unknown Turf'}",
        f"Amount Paid     : Rs. {booking.amount}",
        f"Payment ID      : {booking.payment_id or 'Pending'}",
        f"Booking Date    : {booking.booking_date.strftime('%d-%m-%Y')}",
        f"Booking Time    : {booking.booking_date.strftime('%I:%M %p')}",
        "",
        "Booked Slots:",
    ]

    if slot_lines:
        for slot_line in slot_lines:
            ticket_lines.append(f"- {slot_line}")
    else:
        ticket_lines.append("- No slot details available")

    ticket_lines.extend([
        "",
        "Please carry this ticket during your visit.",
        "Thank you for booking with Sport Zone.",
    ])

    response = HttpResponse("\n".join(ticket_lines), content_type='text/plain; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="ticket_{booking_id}.txt"'
    return response
 
def userbookings(request):
    pass
