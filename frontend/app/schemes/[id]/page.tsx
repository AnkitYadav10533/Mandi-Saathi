"use client";
import { useParams } from "next/navigation";
import { SchemeDetailPage } from "@/components/WorkspacePages";
export default function Page(){const p=useParams<{id:string}>();return <SchemeDetailPage id={p.id}/>}
