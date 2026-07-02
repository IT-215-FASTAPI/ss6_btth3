from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, field_validator
from typing import Optional
from enum import Enum

from data import rooms, room_bookings


# ==================== Enums ====================

class RoomStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    IN_USE = "IN_USE"
    MAINTENANCE = "MAINTENANCE"


class Slot(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    EVENING = "EVENING"


# ==================== Schemas ====================

class RoomRequest(BaseModel):
    code: str
    name: str
    capacity: int
    status: RoomStatus

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("name không được rỗng")
        return v

    @field_validator("capacity")
    @classmethod
    def capacity_positive(cls, v):
        if v <= 0:
            raise ValueError("capacity phải lớn hơn 0")
        return v


class RoomBookingRequest(BaseModel):
    room_id: int
    class_name: str
    student_count: int
    date: str
    slot: Slot

    @field_validator("student_count")
    @classmethod
    def student_count_positive(cls, v):
        if v <= 0:
            raise ValueError("student_count phải lớn hơn 0")
        return v


app = FastAPI()


# ==================== Rooms ====================

@app.post("/rooms", tags=["Rooms"], status_code=status.HTTP_201_CREATED)
def create_room(room_request: RoomRequest):
    for room in rooms:
        if room["code"] == room_request.code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mã phòng (code) đã tồn tại"
            )

    new_id = max([r["id"] for r in rooms], default=0) + 1
    new_room = {
        "id": new_id,
        "code": room_request.code,
        "name": room_request.name,
        "capacity": room_request.capacity,
        "status": room_request.status.value,
    }
    rooms.append(new_room)
    return {
        "status": "success",
        "message": "Thêm phòng học thành công",
        "data": new_room
    }


@app.get("/rooms", tags=["Rooms"], status_code=status.HTTP_200_OK)
def get_rooms(
    keyword: Optional[str] = None,
    status_filter: Optional[RoomStatus] = None,
    min_capacity: Optional[int] = None,
):
    result = rooms

    if keyword:
        kw = keyword.lower()
        result = [
            r for r in result
            if kw in r["code"].lower() or kw in r["name"].lower()
        ]

    if status_filter is not None:
        result = [r for r in result if r["status"] == status_filter.value]

    if min_capacity is not None:
        result = [r for r in result if r["capacity"] >= min_capacity]

    return {
        "status": "success",
        "message": "Lấy danh sách phòng học thành công",
        "data": result
    }


@app.get("/rooms/{room_id}", tags=["Rooms"], status_code=status.HTTP_200_OK)
def get_room_by_id(room_id: int):
    for room in rooms:
        if room["id"] == room_id:
            return {
                "status": "success",
                "message": "Lấy chi tiết phòng học thành công",
                "data": room
            }

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Room not found"
    )


@app.put("/rooms/{room_id}", tags=["Rooms"], status_code=status.HTTP_200_OK)
def update_room(room_id: int, room_request: RoomRequest):
    target_room = None
    for room in rooms:
        if room["id"] == room_id:
            target_room = room
            break

    if target_room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found"
        )

    for room in rooms:
        if room["code"] == room_request.code and room["id"] != room_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mã phòng (code) đã tồn tại"
            )

    target_room["code"] = room_request.code
    target_room["name"] = room_request.name
    target_room["capacity"] = room_request.capacity
    target_room["status"] = room_request.status.value

    return {
        "status": "success",
        "message": "Cập nhật phòng học thành công",
        "data": target_room
    }


@app.delete("/rooms/{room_id}", tags=["Rooms"], status_code=status.HTTP_200_OK)
def delete_room(room_id: int):
    for room in rooms:
        if room["id"] == room_id:
            rooms.remove(room)
            return {
                "status": "success",
                "message": "Xoá phòng học thành công",
                "data": room
            }

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Room not found"
    )


# ==================== Room Bookings ====================

@app.post("/room-bookings", tags=["Room Bookings"], status_code=status.HTTP_201_CREATED)
def create_room_booking(booking_request: RoomBookingRequest):
    # 1. room_id phải tồn tại
    target_room = None
    for room in rooms:
        if room["id"] == booking_request.room_id:
            target_room = room
            break

    if target_room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found"
        )

    # 2. Phòng phải AVAILABLE
    if target_room["status"] != RoomStatus.AVAILABLE.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phòng không ở trạng thái AVAILABLE"
        )

    # 3. student_count không vượt quá capacity
    if booking_request.student_count > target_room["capacity"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Số lượng học viên vượt quá sức chứa phòng"
        )

    # 4. Không được trùng date + slot cho cùng 1 phòng
    for booking in room_bookings:
        if (
            booking["room_id"] == booking_request.room_id
            and booking["date"] == booking_request.date
            and booking["slot"] == booking_request.slot.value
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phòng đã được đặt trong ngày và ca học này"
            )

    new_id = max([b["id"] for b in room_bookings], default=0) + 1
    new_booking = {
        "id": new_id,
        "room_id": booking_request.room_id,
        "class_name": booking_request.class_name,
        "student_count": booking_request.student_count,
        "date": booking_request.date,
        "slot": booking_request.slot.value,
    }
    room_bookings.append(new_booking)
    return {
        "status": "success",
        "message": "Đặt lịch phòng học thành công",
        "data": new_booking
    }


@app.get("/room-bookings", tags=["Room Bookings"], status_code=status.HTTP_200_OK)
def get_room_bookings():
    return {
        "status": "success",
        "message": "Lấy danh sách lịch đặt phòng thành công",
        "data": room_bookings
    }