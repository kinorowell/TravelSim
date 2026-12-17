from math import *
from datetime import datetime, timedelta
from typing import Literal
from pydantic import BaseModel, Field, model_validator

R = 6371008.8

class Point(BaseModel):
    x: float = Field(ge=-180, le=180)
    y: float = Field(ge=-90, le=90)
    wait: float = Field(default=0, ge=0, le=86400)
    name: str = Field(default="", max_length=120)

class Scene(BaseModel):
    points: list[Point] = Field(min_length=1, max_length=50000)
    start: datetime
    crs: Literal["GCJ-02", "WGS-84"]
    speed: float = Field(ge=0, le=600)
    scale: float = Field(gt=0, le=120)
    mode: str = Field(max_length=32)
    repeat: Literal["once","loop","return"] = "once"

    @model_validator(mode="after")
    def check_start(self):
        if not self.start.tzinfo or not 1900 <= self.start.year <= 9000:
            raise ValueError("需要带时区的起始时间")
        return self

def leg(a,b):
    p,q,d = radians(a.y),radians(b.y),radians(b.x-a.x)
    h = sin((q-p)/2)**2+cos(p)*cos(q)*sin(d/2)**2
    return 2*R*asin(min(1,sqrt(h))), degrees(atan2(sin(d)*cos(q),cos(p)*sin(q)-sin(p)*cos(q)*cos(d)))%360

def move(a,heading,meters):
    p,t,d = radians(a.y),radians(heading),meters/R
    y = asin(max(-1,min(1,sin(p)*cos(d)+cos(p)*sin(d)*cos(t))))
    dx = atan2(sin(t)*sin(d)*cos(p),cos(d)-sin(p)*sin(y))
    return Point(x=(a.x+degrees(dx)+540)%360-180,y=degrees(y))

class Engine:
    def __init__(self,s):
        self.scene=s
        self.path=s.points[:]
        if s.repeat=="loop" and len(self.path)>1:
            self.path.append(s.points[0].model_copy(update={"wait":0}))
        self.length=sum(leg(a,b)[0] for a,b in zip(self.path,self.path[1:]))
        if s.repeat!="once" and 0 < self.length < 1:
            raise ValueError("循环路线至少 1 米")
        self.pos=self.path[0]
        self.i=0
        self.wait=self.pos.wait
        self.heading=leg(self.pos,self.path[1])[1] if self.length else 0
        self.elapsed=self.distance=self.progress=self.power=0.
        self.running=self.manual=self.done=False
        self.trail=[[self.pos.y,self.pos.x]]

    def steer(self,x,y,boost=False):
        self.power=min(1,hypot(x,y))*(2 if boost else 1)
        if self.power:
            self.manual=self.running=True
            self.done=False
            self.wait=0
            self.heading=degrees(atan2(x,y))%360

    def record(self):
        self.trail.append([self.pos.y,self.pos.x])
        if len(self.trail)>3000:
            self.trail=self.trail[::2]+self.trail[-1:]

    def advance(self,seconds):
        v=self.scene.speed/3.6
        self.elapsed+=seconds
        if self.manual:
            d=v*self.power*seconds
            if d:
                self.pos=move(self.pos,self.heading,d)
                self.distance+=d
                self.record()
            return
        while seconds>0:
            t=min(seconds,self.wait)
            seconds-=t
            self.wait-=t
            if self.wait or not self.length:
                return
            if self.i==len(self.path)-1:
                if self.scene.repeat=="once":
                    self.running=False
                    self.done=True
                    self.elapsed-=seconds
                    return
                if self.scene.repeat=="return":
                    self.path.reverse()
                else:
                    self.wait=self.path[0].wait
                self.progress=self.i=0
                continue
            if not v or not seconds:
                return
            target=self.path[self.i+1]
            d,self.heading=leg(self.pos,target)
            step=min(d,seconds*v)
            self.distance+=step
            self.progress+=step
            if step<d:
                self.pos=move(self.pos,self.heading,step)
                self.record()
                return
            self.i+=1
            self.pos=target
            self.wait=target.wait
            self.record()
            seconds=max(0,seconds-d/v)
            if not seconds and not self.wait and self.i==len(self.path)-1 and self.scene.repeat=="once":
                self.done=True
                self.running=False

    def state(self):
        s=self.scene
        now=s.start+timedelta(seconds=self.elapsed)
        left=max(0,self.length-self.progress)
        eta=left*3.6/s.speed+self.wait+sum(p.wait for p in self.path[self.i+1:]) if s.speed and not self.manual else None
        return dict(longitude=self.pos.x,latitude=self.pos.y,coordinateSystem=s.crs,
            speed=s.speed/3.6*(self.power if self.manual else 1) if self.running and not self.wait and (self.manual or self.length) else 0,
            heading=self.heading,accuracy=5,altitude=None,movementMode=s.mode,
            simulatedTime=now.isoformat(timespec="milliseconds"),timeScale=s.scale,
            running=self.running,manual=self.manual,done=self.done,wait=self.wait,
            distance=self.distance,remaining=None if self.manual else left,
            progress=min(1,self.progress/self.length) if self.length and not self.manual else 0,
            eta=(now+timedelta(seconds=eta)).isoformat() if eta is not None and eta<1e10 else None)

