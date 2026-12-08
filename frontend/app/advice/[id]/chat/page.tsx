"use client";
import {useParams} from "next/navigation";
import { ConsultationExperience } from "@/components/ConsultationExperience";
export default function Page(){const{id}=useParams<{id:string}>();return <ConsultationExperience initialSessionId={id}/>}
