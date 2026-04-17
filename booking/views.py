from calendar import monthrange

from django.shortcuts import redirect, render, get_object_or_404
from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from .models import BookingSlotTable as BookingSlot
from .models import UserBookingTable as userBooking
from turfowner.models import turf_table
import uuid
import re
from datetime import datetime


BASE_EMAIL = getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@sportzone.local')


def bookslots(request, id):
    # Get the turf instance
    turf = get_object_or_404(turf_table, id=id)

    if request.method == "POST":
        # Get the selected slot IDs from the form (list of selected slot start times)
        selected_slots = request.POST.getlist("slot_ids[]")
        print("Selected slots:", selected_slots)
        booking_slot_table = BookingSlot.objects.filter(turf=turf, expired=False).first()

        if booking_slot_table:
            updated_slots = []  # This will store the updated slot data
            booked_slots = []  # This will store the booked slot details

            for slot in booking_slot_table.slots:
                # Check if the slot is selected and available
                if slot['start_time'] in selected_slots and slot['status'] == "available":
                    slot['status'] = "booked"
                    slot['user'] = request.user.username

                    # Create a dictionary for booked slots to be stored in userBooking
                    userslot_dict = {
                        'start_time': slot['start_time'],
                        'end_time': slot['end_time'],
                        'user': request.user.username,
                        'expired': False
                    }
                    booked_slots.append(userslot_dict)  # Add to booked slots

                updated_slots.append(slot)  # Add slot to updated list (whether booked or not)

            # Calculate the total amount based on the number of booked slots
            rent_text = str(turf.rent or '')
            rent_digits = re.sub(r'\D', '', rent_text)
            try:
                rent_per_hour = int(rent_digits) if rent_digits else 0
            except (ValueError, TypeError):
                rent_per_hour = 0

            amount = len(booked_slots) * rent_per_hour

            # Create a user booking record
            bid = userBooking.objects.create(
                turfname=turf,
                customer=request.user,
                slots=booked_slots,
                amount=amount,
                payment_id="",
            )

            # Save the updated slots back to the BookingSlotTable instance
            booking_slot_table.slots = updated_slots
            booking_slot_table.save()

            context = {
                'amount_display': amount,
                'bid': bid.id,
                'turf_name': turf.name,
            }
            return render(request, 'bookingsuccess.html', context)


        else:
            # Handle the case when booking slots are unavailable
            return render(request, 'booking_error.html', {'error': 'No available slots for your selection.'})

def payment_success(request):
    if request.method != 'POST':
        return redirect('userhome')

    bid = request.POST.get('bid')
    card_number = request.POST.get('card_number', '').strip()
    expiry_month = request.POST.get('expiry_month', '').strip()
    expiry_year = request.POST.get('expiry_year', '').strip()
    cvv = request.POST.get('cvv', '').strip()

    errors = []
    cleaned_card = re.sub(r'\D', '', card_number)

    try:
        booking = userBooking.objects.get(id=bid, customer=request.user)
    except userBooking.DoesNotExist:
        return redirect('userhome')

    if not cleaned_card.isdigit() or len(cleaned_card) != 16:
        errors.append('Enter a valid 16-digit card number.')

    if not re.fullmatch(r'(0[1-9]|1[0-2])', expiry_month):
        errors.append('Select a valid expiry month.')

    if not re.fullmatch(r'\d{4}', expiry_year):
        errors.append('Select a valid expiry year.')
    elif re.fullmatch(r'(0[1-9]|1[0-2])', expiry_month):
        now = datetime.now()
        month = int(expiry_month)
        year = int(expiry_year)
        last_day = monthrange(year, month)[1]
        expiry_date = datetime(year, month, last_day, 23, 59, 59)
        if expiry_date < now:
            errors.append('Card expiry must be a current or future date.')

    if not re.fullmatch(r'\d{3}', cvv):
        errors.append('Enter a valid 3-digit CVV.')

    if errors:
        return render(request, 'bookingsuccess.html', {
            'bid': bid,
            'turf_name': booking.turfname.name,
            'amount_display': booking.amount,
            'errors': errors,
            'card_number': card_number,
            'expiry_month': expiry_month,
            'expiry_year': expiry_year,
            'cvv': cvv,
        })

    booking.payment_id = f'DUMMY-{uuid.uuid4().hex[:12].upper()}'
    if not booking.name:
        booking.name = request.user.get_full_name() or request.user.username
    booking.save()

    email_subject = 'Sport Zone Booking Confirmation'
    email_body = (
        f'Hello {request.user.username},\n\n'
        f'Your booking has been confirmed.\n\n'
        f'Booking ID: {booking.id}\n'
        f'Turf: {booking.turfname.name}\n'
        f'Amount: ₹{booking.amount}\n'
        f'Slots: {booking.slots}\n'
        f'Date: {booking.booking_date}\n\n'
        f'Download your ticket here: {request.build_absolute_uri(reverse("download_ticket", args=[booking.id]))}\n\n'
        'Thank you for booking with Sport Zone!'
    )
    recipient = request.user.email if request.user.email else None

    if recipient:
        try:
            send_mail(
                email_subject,
                email_body,
                BASE_EMAIL,
                [recipient],
                fail_silently=False,
            )
        except Exception:
            pass

    return render(request, 'payment_success.html', {
        'booking': booking,
        'masked_card_number': f'**** **** **** {cleaned_card[-4:]}',
        'expiry_display': f'{expiry_month}/{expiry_year[-2:]}',
    })


def userbookings(request):
    bookings=userBooking.objects.filter(customer=request.user).all()

    return render(request,'mybooking.html',{'bookings':bookings})


def addname(request,bid):
    bookings=userBooking.objects.get(id=bid)

    if request.method=='POST':
        name=request.POST['name']

        bookings.name=name
        bookings.save()

        
        booking=userBooking.objects.filter(customer=request.user).all()
  
        return render(request,'mybooking.html',{'bookings':booking}) 


def cancelbooking(request, tid, bid):

    turf = get_object_or_404(turf_table, id=tid)
    booking_slot = get_object_or_404(BookingSlot, turf=turf, expired=False)
    userbook=userBooking.objects.get(id=bid)
    for i in userbook.slots:
        print(i['start_time'])

        for slots in booking_slot.slots:
             if slots['start_time']==i['start_time']:
                 slots['status']='available'
                 slots['user']=None
    turf.slots=True
    turf.save()             

    booking_slot.save()         
    userbook.delete()

    bookings=userBooking.objects.filter(customer=request.user).all()
  
    return render(request,'mybooking.html',{'bookings':bookings})
