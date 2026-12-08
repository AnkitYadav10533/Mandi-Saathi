"use client";
import { useParams } from "next/navigation";
import { MandiDetailPage } from "@/components/WorkspacePages";
export default function Page(){const p=useParams<{id:string}>();return <MandiDetailPage id={p.id}/>}
